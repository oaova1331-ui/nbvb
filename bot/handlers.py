# -*- coding: utf-8 -*-
import logging
import os
import threading
import time

import requests

import config
from bot import db, ui
from bot.api import TGError

log = logging.getLogger("astra.h")
tg = None
BOT_USERNAME = ""
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def init(tg_client, username):
    global tg, BOT_USERNAME
    tg, BOT_USERNAME = tg_client, username


def is_admin(uid):
    return uid in config.ADMIN_IDS


# ───────────── стикеры / фото (с кэшем file_id) ─────────────
def _tag(path):
    """Короткий отпечаток файла: при замене картинки кэш file_id обновится сам."""
    import hashlib
    try:
        with open(path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()[:8]
    except OSError:
        return "x"


def send_sticker(chat_id, name):
    key = f"sticker:{name}:{_tag(os.path.join(ASSETS, 'stickers', name + '.webp'))}"
    fid = db.kv_get(key)
    try:
        if fid:
            try:
                return tg.call("sendSticker", chat_id=chat_id, sticker=fid)
            except TGError:
                pass
        path = os.path.join(ASSETS, "stickers", name + ".webp")
        with open(path, "rb") as f:
            r = tg.call("sendSticker", chat_id=chat_id, files={"sticker": (name + ".webp", f, "image/webp")})
        db.kv_set(key, r["sticker"]["file_id"])
        return r
    except (TGError, OSError) as e:
        log.warning("sticker %s: %s", name, e)


def send_photo(chat_id, banner, caption, markup):
    key = f"photo:{banner}:{_tag(os.path.join(ASSETS, 'banners', banner + '.jpg'))}"
    fid = db.kv_get(key)
    if fid:
        try:
            return tg.call("sendPhoto", chat_id=chat_id, photo=fid, caption=caption, parse_mode="HTML", reply_markup=markup)
        except TGError as e:
            if e.code != 400:
                raise
    try:
        with open(os.path.join(ASSETS, "banners", banner + ".jpg"), "rb") as f:
            r = tg.call("sendPhoto", chat_id=chat_id, files={"photo": (banner + ".jpg", f, "image/jpeg")},
                        caption=caption, parse_mode="HTML", reply_markup=markup)
        db.kv_set(key, r["photo"][-1]["file_id"])
        return r
    except OSError:
        return tg.send(chat_id, caption, markup)


def show(chat_id, msg, text, markup=None, banner=None):
    """Показывает экран, редактируя текущее сообщение; если тип не совпадает — удаляет и шлёт новое."""
    is_photo = bool(msg and msg.get("photo"))
    mid = msg["message_id"] if msg else None
    try:
        if msg and banner is None and not is_photo:
            tg.call("editMessageText", chat_id=chat_id, message_id=mid, text=text, parse_mode="HTML",
                    reply_markup=markup, link_preview_options={"is_disabled": True})
            return
        if msg and banner and is_photo:
            fid = db.kv_get(f"photo:{banner}:{_tag(os.path.join(ASSETS, 'banners', banner + '.jpg'))}")
            if fid:
                tg.call("editMessageMedia", chat_id=chat_id, message_id=mid,
                        media={"type": "photo", "media": fid, "caption": text, "parse_mode": "HTML"}, reply_markup=markup)
                return
    except TGError as e:
        if "not modified" in e.desc.lower():
            return
        log.info("edit fallback: %s", e)
    if msg:
        tg.safe("deleteMessage", chat_id=chat_id, message_id=mid)
    if banner:
        send_photo(chat_id, banner, text, markup)
    else:
        tg.send(chat_id, text, markup)


# ───────────── выдача ключа ─────────────
def deliver_key(uid, headline, sticker="ok"):
    u = db.get_user(uid)
    send_sticker(uid, sticker)
    text = f"{headline}\n\n" + ui.key_text(u)
    tg.send(uid, text, ui.key_kb(u))


def send_menu(uid, user, with_sticker=True):
    if with_sticker:
        send_sticker(uid, "hello")
    tg.send(uid, ui.main_text(user), ui.main_kb(user))


# ───────────── оплата ─────────────
def complete_payment(pid, notify_admin=True):
    p = db.get_payment(pid)
    plan = ui.plan_by_id(p["plan_id"])
    uid = p["user_id"]
    u = db.get_user(uid)
    exp = db.extend(uid, plan["days"])
    # реферальный бонус
    if config.REF_ENABLED and u["ref_by"] and not u["ref_rewarded"]:
        db.q("UPDATE users SET ref_rewarded=1 WHERE id=?", (uid,), commit=True)
        db.extend(u["ref_by"], config.REF_BONUS_DAYS)
        tg.safe("sendMessage", chat_id=u["ref_by"], parse_mode="HTML",
                text=f"🎉 Ваш друг оплатил подписку! Вам начислено <b>+{config.REF_BONUS_DAYS} {ui.plural_days(config.REF_BONUS_DAYS)}</b>.")
    deliver_key(uid, f"✅ <b>Оплата получена!</b>\nТариф: {ui.esc(plan['title'])}")
    if notify_admin:
        for a in config.ADMIN_IDS:
            tg.safe("sendMessage", chat_id=a, parse_mode="HTML",
                    text=f"💰 Оплата #{pid}: {p['amount']:g} {p['currency']} · {ui.esc(plan['title'])} · "
                         f"<a href=\"tg://user?id={uid}\">{uid}</a> ({p['method']})")


def cryptobot(method, **params):
    r = requests.post(f"{config.CRYPTOBOT_API}/{method}", json=params,
                      headers={"Crypto-Pay-API-Token": config.CRYPTOBOT_TOKEN}, timeout=20)
    j = r.json()
    if not j.get("ok"):
        raise RuntimeError(str(j))
    return j["result"]


def crypto_poll():
    """Проверяет неоплаченные крипто-счета (вызывается планировщиком). Возвращает число подтверждённых."""
    if not config.CRYPTOBOT_TOKEN:
        return 0
    rows = db.q("SELECT * FROM payments WHERE method='crypto' AND status='pending' AND created>?",
                (db.now() - 6 * 3600,), all_=True)
    if not rows:
        return 0
    ids = ",".join(str(r["ext_id"]) for r in rows if r["ext_id"])
    res = cryptobot("getInvoices", invoice_ids=ids)
    items = res.get("items", res) if isinstance(res, dict) else res
    paid = {str(i["invoice_id"]) for i in items if i.get("status") == "paid"}
    n = 0
    for r in rows:
        if str(r["ext_id"]) in paid and db.mark_paid(r["id"]):
            complete_payment(r["id"])
            n += 1
    return n


def start_payment(uid, chat_id, msg, method, plan_id):
    plan = ui.plan_by_id(plan_id)
    if not plan:
        return
    if method == "stars" and config.PAY_STARS:
        pid = db.new_payment(uid, plan_id, "stars", plan["price_stars"], "XTR")
        tg.call("sendInvoice", chat_id=chat_id, title=f"{config.BRAND} — {plan['title']}",
                description=f"Подписка на {plan['days']} {ui.plural_days(plan['days'])}. Ключ придёт сразу после оплаты.",
                payload=f"pay:{pid}", provider_token="", currency="XTR",
                prices=[{"label": plan["title"], "amount": plan["price_stars"]}])
    elif method == "manual" and config.PAY_MANUAL:
        pid = db.new_payment(uid, plan_id, "manual", plan["price_rub"], "RUB")
        text = (f"<b>💳 Оплата картой / СБП</b>\n"
                f"Тариф: <b>{ui.esc(plan['title'])}</b>\nСумма: <b>{plan['price_rub']} ₽</b>\n\n"
                f"{config.MANUAL_REQUISITES}\n\n"
                "1️⃣ Переведите точную сумму по реквизитам\n"
                "2️⃣ Нажмите «Я оплатил» и пришлите скриншот чека\n"
                "Ключ придёт сразу после проверки (обычно несколько минут).")
        show(chat_id, msg, text, ui.kb([ui.btn("✅ Я оплатил", f"paid:{pid}", style="success")],
                                       ui.back_row(f"plan:{plan_id}")), banner=None)
    elif method == "crypto" and config.CRYPTOBOT_TOKEN:
        pid = db.new_payment(uid, plan_id, "crypto", plan["price_usdt"], config.CRYPTOBOT_ASSET)
        try:
            inv = cryptobot("createInvoice", asset=config.CRYPTOBOT_ASSET, amount=str(plan["price_usdt"]),
                            description=f"{config.BRAND} — {plan['title']}", payload=str(pid),
                            paid_btn_name="openBot", paid_btn_url=f"https://t.me/{BOT_USERNAME}", expires_in=3600)
        except Exception as e:
            log.error("cryptobot: %s", e)
            db.set_payment(pid, status="error")
            tg.send(chat_id, "⚠️ Не удалось создать счёт. Попробуйте другой способ или напишите в поддержку.")
            return
        db.set_payment(pid, ext_id=str(inv["invoice_id"]))
        url = inv.get("bot_invoice_url") or inv.get("pay_url")
        text = (f"<b>🪙 Оплата криптовалютой</b>\nТариф: <b>{ui.esc(plan['title'])}</b>\n"
                f"Сумма: <b>{plan['price_usdt']} {config.CRYPTOBOT_ASSET}</b>\n\n"
                "Нажмите «Оплатить» — счёт откроется в @CryptoBot. Ключ придёт автоматически после оплаты.")
        show(chat_id, msg, text, ui.kb([ui.btn("💎 Оплатить", url=url, style="success")],
                                       [ui.btn("🔄 Проверить оплату", f"chk:{pid}")], ui.back_row(f"plan:{plan_id}")))


def forward_proof(uid, message):
    state = db.state_get(uid)
    pid = int(state.split(":")[1])
    p = db.get_payment(pid)
    if not p or p["status"] != "pending" or p["user_id"] != uid:
        db.state_set(uid, None)
        return
    db.set_payment(pid, status="review", proof=str(message.get("message_id")))
    db.state_set(uid, None)
    plan = ui.plan_by_id(p["plan_id"])
    u = db.get_user(uid)
    for a in config.ADMIN_IDS:
        tg.safe("copyMessage", chat_id=a, from_chat_id=uid, message_id=message["message_id"])
        tg.safe("sendMessage", chat_id=a, parse_mode="HTML",
                text=(f"🧾 <b>Заявка на оплату #{pid}</b>\n"
                      f"Пользователь: <a href=\"tg://user?id={uid}\">{ui.esc(u['first_name'] or str(uid))}</a> "
                      f"(@{u['username'] or '—'}, <code>{uid}</code>)\n"
                      f"Тариф: {ui.esc(plan['title'])} · {p['amount']:g} {p['currency']}"),
                reply_markup=ui.kb([ui.btn("✅ Подтвердить", f"adm_ok:{pid}", style="success"),
                                    ui.btn("❌ Отклонить", f"adm_no:{pid}", style="danger")]))
    tg.send(uid, "🕐 Скриншот отправлен на проверку. Как только оплату подтвердят — ключ придёт сюда.")


# ───────────── callbacks ─────────────
def on_callback(cq):
    uid = cq["from"]["id"]
    data = cq.get("data", "")
    msg = cq.get("message")
    chat_id = msg["chat"]["id"] if msg else uid
    u, _ = db.touch_user(uid, cq["from"].get("username"), cq["from"].get("first_name"))
    if u["banned"]:
        return tg.safe("answerCallbackQuery", callback_query_id=cq["id"])
    answer = {"callback_query_id": cq["id"]}
    parts = data.split(":")
    cmd = parts[0]

    if cmd in ("adm_ok", "adm_no"):
        tg.safe("answerCallbackQuery", **answer)
        return admin_decision(uid, msg, cmd, int(parts[1]))

    if cmd == "trial":
        if not (db.trial_available(u) and db.claim_trial(uid)):
            return tg.safe("answerCallbackQuery", **answer, text="Пробный период уже использован", show_alert=True)
        db.extend(uid, config.TRIAL_DAYS, trial=True)
        tg.safe("answerCallbackQuery", **answer, text="🎁 Пробный период активирован!")
        if msg:
            tg.safe("deleteMessage", chat_id=chat_id, message_id=msg["message_id"])
        return deliver_key(uid, f"🎁 <b>Пробный период активирован</b> на {config.TRIAL_DAYS} {ui.plural_days(config.TRIAL_DAYS)}!", "gift")

    if cmd == "chk":
        p = db.get_payment(int(parts[1]))
        if p and p["user_id"] == uid and p["status"] == "pending" and p["method"] == "crypto":
            try:
                crypto_poll()
            except Exception as e:
                log.error("crypto check: %s", e)
        p = db.get_payment(int(parts[1]))
        txt = "✅ Оплата получена!" if p and p["status"] == "paid" else "Пока не вижу оплату. Попробуйте через минуту."
        return tg.safe("answerCallbackQuery", **answer, text=txt, show_alert=not (p and p["status"] == "paid"))

    tg.safe("answerCallbackQuery", **answer)

    if cmd == "menu":
        show(chat_id, msg, ui.main_text(u), ui.main_kb(u))
    elif cmd == "trialinfo":
        show(chat_id, msg, ui.trial_text(u), ui.trial_kb(u))
    elif cmd == "about":
        show(chat_id, msg, ui.about_text(), ui.kb([ui.btn("💳 Тарифы", "plans", style="primary", icon="card")], ui.back_row()))
    elif cmd == "faq":
        show(chat_id, msg, ui.faq_text(), ui.kb(ui.back_row()))
    elif cmd == "plans":
        show(chat_id, msg, ui.plans_text(), ui.plans_kb(), banner="plans")
    elif cmd == "plan":
        plan = ui.plan_by_id(parts[1])
        if plan:
            show(chat_id, msg, ui.methods_text(plan), ui.methods_kb(plan), banner="plans")
    elif cmd == "pay":
        start_payment(uid, chat_id, msg, parts[1], parts[2])
    elif cmd == "paid":
        p = db.get_payment(int(parts[1]))
        if p and p["user_id"] == uid and p["status"] == "pending":
            db.state_set(uid, f"proof:{p['id']}")
            tg.send(uid, "📸 Пришлите <b>скриншот или фото чека</b> одним сообщением.")
    elif cmd == "key":
        show(chat_id, msg, ui.key_text(u), ui.key_kb(u), banner="profile")
    elif cmd == "guide":
        p = parts[1] if parts[1] in ui.PLATFORMS else "ios"
        show(chat_id, msg, ui.guide_text(p, u), ui.guide_kb(p, u), banner="guide")
    elif cmd == "profile":
        show(chat_id, msg, ui.profile_text(u), ui.profile_kb(), banner="profile")
    elif cmd == "ref" and config.REF_ENABLED:
        show(chat_id, msg, ui.ref_text(u, BOT_USERNAME), ui.ref_kb(u, BOT_USERNAME), banner="ref")


def admin_decision(admin_id, msg, cmd, pid):
    if not is_admin(admin_id):
        return
    p = db.get_payment(pid)
    if not p:
        return
    mark = ""
    if cmd == "adm_ok":
        if db.mark_paid(pid):
            complete_payment(pid, notify_admin=False)
            mark = "✅ Подтверждено"
        else:
            mark = f"Уже обработано ({p['status']})"
    else:
        if p["status"] in ("pending", "review"):
            db.set_payment(pid, status="rejected")
            tg.safe("sendMessage", chat_id=p["user_id"], text="❌ Оплата не подтверждена. Если это ошибка — напишите в поддержку.")
            mark = "❌ Отклонено"
        else:
            mark = f"Уже обработано ({p['status']})"
    if msg:
        tg.safe("editMessageText", chat_id=msg["chat"]["id"], message_id=msg["message_id"], parse_mode="HTML",
                text=f"{msg.get('text', '')}\n\n<b>{mark}</b> (админ {admin_id})")


# ───────────── платежи Stars ─────────────
def on_pre_checkout(q):
    ok, err = False, "Платёж не найден"
    try:
        pid = int(q["invoice_payload"].split(":")[1])
        p = db.get_payment(pid)
        if p and p["user_id"] == q["from"]["id"] and p["status"] == "pending":
            ok = True
    except (ValueError, IndexError):
        pass
    tg.safe("answerPreCheckoutQuery", pre_checkout_query_id=q["id"], ok=ok, **({} if ok else {"error_message": err}))


def on_successful_payment(uid, sp):
    try:
        pid = int(sp["invoice_payload"].split(":")[1])
    except (ValueError, IndexError):
        return
    db.set_payment(pid, ext_id=sp.get("telegram_payment_charge_id"))
    if db.mark_paid(pid):
        complete_payment(pid)


# ───────────── сообщения и команды ─────────────
def on_message(m):
    uid = m["from"]["id"]
    chat = m["chat"]
    if chat.get("type") != "private":
        return
    if m.get("successful_payment"):
        return on_successful_payment(uid, m["successful_payment"])
    text = (m.get("text") or "").strip()
    ref = None
    if text.startswith("/start") and " ref_" in text:
        try:
            ref = int(text.split("ref_", 1)[1].split()[0])
        except ValueError:
            ref = None
    u, is_new = db.touch_user(uid, m["from"].get("username"), m["from"].get("first_name"), ref_by=ref)
    if u["banned"]:
        return

    if is_admin(uid) and text.startswith("/"):
        if admin_command(uid, m, text):
            return

    cmd = text.split()[0].split("@")[0].lower() if text.startswith("/") else ""
    if cmd in ("/start", "/menu"):
        db.state_set(uid, None)
        return send_menu(uid, u, with_sticker=(cmd == "/start"))
    if cmd == "/key":
        return tg.send(uid, ui.key_text(u), ui.key_kb(u))
    if cmd == "/buy":
        return send_photo(uid, "plans", ui.plans_text(), ui.plans_kb())
    if cmd == "/help":
        return tg.send(uid, ui.faq_text(), ui.kb([ui.btn("💬 Поддержка", url=config.SUPPORT_URL)] if config.SUPPORT_URL else [],
                                                 ui.back_row()))

    st = db.state_get(uid)
    if st and st.startswith("proof:") and not text.startswith("/"):
        if m.get("photo") or m.get("document"):
            return forward_proof(uid, m)
        return tg.send(uid, "📸 Пришлите чек фото или файлом. Отмена — /start")
    send_menu(uid, u, with_sticker=False)


def admin_command(uid, m, text):
    parts = text.split(maxsplit=2)
    cmd = parts[0].split("@")[0].lower()
    if cmd == "/admin":
        s = db.stats()
        tg.send(uid, (f"<b>🛠 Админ-панель {ui.esc(config.BRAND)}</b>\n\n"
                      f"Пользователей: <b>{s['users']}</b> (+{s['today']} за сутки)\n"
                      f"Активных подписок: <b>{s['active']}</b>\n"
                      f"Брали пробный: <b>{s['trial']}</b>\n"
                      f"Оплат: <b>{s['paid']}</b>\n"
                      f"Выручка: <b>{s['rub']:g} ₽</b> · <b>{s['stars']:g} ⭐</b> · <b>{s['usdt']:g}</b> крипто\n\n"
                      "<b>Команды</b>\n"
                      "<code>/grant ID ДНИ</code> — выдать подписку\n"
                      "<code>/revoke ID</code> — закрыть подписку\n"
                      "<code>/user ID</code> — карточка клиента\n"
                      "<code>/broadcast текст</code> — рассылка (или ответом на сообщение)"))
        return True
    if cmd == "/grant" and len(parts) == 3:
        try:
            target, days = int(parts[1]), int(parts[2])
        except ValueError:
            tg.send(uid, "Формат: /grant ID ДНИ")
            return True
        if not db.get_user(target):
            tg.send(uid, "Пользователь не найден (он должен хотя бы раз запустить бота).")
            return True
        exp = db.extend(target, days)
        tg.send(uid, f"✅ Выдано +{days} дн. Действует до {ui.fmt_date(exp)}")
        tg.safe("sendMessage", chat_id=target, parse_mode="HTML", text=f"🎁 Администратор выдал вам <b>+{days} {ui.plural_days(days)}</b> подписки!")
        deliver_key(target, "🔑 <b>Ваша подписка</b>")
        return True
    if cmd == "/revoke" and len(parts) >= 2:
        try:
            db.revoke(int(parts[1]))
            tg.send(uid, "Подписка закрыта. ⚠️ Если у всех клиентов один общий ключ — на сервере он продолжит работать, отзывайте его в панели VPN.")
        except ValueError:
            tg.send(uid, "Формат: /revoke ID")
        return True
    if cmd == "/user" and len(parts) >= 2:
        try:
            t = db.get_user(int(parts[1]))
        except ValueError:
            t = None
        if not t:
            tg.send(uid, "Не найден")
        else:
            tg.send(uid, f"<b>{ui.esc(t['first_name'] or '')}</b> @{t['username'] or '—'} <code>{t['id']}</code>\n"
                         f"До: {ui.fmt_date(t['expires_at']) if t['expires_at'] else '—'}\nПробный: {t['trial_used']}\n"
                         f"Рефералов: {db.referrals_count(t['id'])}\nКлюч: <code>{ui.esc(t['key'] or '—')}</code>")
        return True
    if cmd == "/broadcast":
        reply = m.get("reply_to_message")
        body = text.split(maxsplit=1)[1] if len(text.split(maxsplit=1)) > 1 else None
        if not reply and not body:
            tg.send(uid, "Напишите: /broadcast текст — или ответьте /broadcast на готовое сообщение.")
            return True
        ids = db.all_user_ids()
        tg.send(uid, f"📣 Рассылка запущена: {len(ids)} получателей.")
        threading.Thread(target=_broadcast, args=(uid, ids, body, reply), daemon=True).start()
        return True
    return False


def _broadcast(admin, ids, body, reply):
    ok = fail = 0
    for i in ids:
        try:
            if reply:
                tg.call("copyMessage", chat_id=i, from_chat_id=reply["chat"]["id"], message_id=reply["message_id"])
            else:
                tg.call("sendMessage", chat_id=i, text=body, parse_mode="HTML")
            ok += 1
        except TGError:
            fail += 1
        time.sleep(0.05)
    tg.safe("sendMessage", chat_id=admin, text=f"📣 Готово: доставлено {ok}, не доставлено {fail}.")


def handle_update(upd):
    try:
        if "callback_query" in upd:
            on_callback(upd["callback_query"])
        elif "pre_checkout_query" in upd:
            on_pre_checkout(upd["pre_checkout_query"])
        elif "message" in upd:
            on_message(upd["message"])
    except Exception:
        log.exception("update failed: %s", str(upd)[:300])
