# -*- coding: utf-8 -*-
"""Тексты и клавиатуры. Всё оформление меню — здесь."""
import html
import time

import config
from bot import db

esc = html.escape


# ───────────── кнопки ─────────────
def norm_url(u):
    """Принимает @ник, ник, t.me/ник, домен или полную ссылку и возвращает валидный URL для кнопки."""
    u = (u or "").strip()
    if not u:
        return ""
    if u.startswith(("http://", "https://", "tg://")):
        return u
    if u.startswith("@"):
        return "https://t.me/" + u[1:]
    if u.startswith(("t.me/", "telegram.me/")):
        return "https://" + u
    if "." in u:
        return "https://" + u
    return "https://t.me/" + u


def btn(text, cb=None, url=None, style=None, icon=None, web_app=None):
    d = {"text": text}
    if cb:
        d["callback_data"] = cb
    if url:
        d["url"] = norm_url(url)
    if web_app:
        d["web_app"] = {"url": web_app}
    if style and config.BUTTON_STYLES:
        d["style"] = style                       # primary (синяя) | success (зелёная) | danger (красная)
    if icon and config.ICON_IDS.get(icon):
        d["icon_custom_emoji_id"] = config.ICON_IDS[icon]
    return d


def emo(name, fallback):
    """Кастомный эмодзи в тексте (если настроен), иначе обычный."""
    cid = config.ICON_IDS.get(name)
    return f'<tg-emoji emoji-id="{cid}">{fallback}</tg-emoji>' if cid else fallback


def kb(*rows):
    return {"inline_keyboard": [list(r) for r in rows if r]}


# ───────────── утилиты ─────────────
def fmt_date(ts):
    t = time.gmtime(ts + config.TZ_OFFSET_HOURS * 3600)
    return time.strftime("%d.%m.%Y %H:%M", t) + f" {config.TZ_NAME}"


def days_left(ts):
    d = (ts - db.now()) / 86400
    return max(0, int(d) if d >= 1 else (1 if d > 0 else 0))


def plural_days(n):
    n = abs(int(n))
    if 11 <= n % 100 <= 14:
        return "дней"
    return {1: "день", 2: "дня", 3: "дня", 4: "дня"}.get(n % 10, "дней")


def plan_by_id(pid):
    return next((p for p in config.PLANS if p["id"] == pid), None)


def pay_methods():
    return [m for m, on in (("stars", config.PAY_STARS), ("manual", config.PAY_MANUAL),
                            ("crypto", bool(config.CRYPTOBOT_TOKEN))) if on]


def fancy_brand():
    return "𝗔𝗦𝗧𝗥𝗔  𝗩𝗣𝗡"


# ───────────── главное меню (как на видео) ─────────────
def main_text(u):
    s = f"<b>{emo('shield', '🛡')} {esc(config.BRAND)}</b>\nБыстрый и стабильный VPN — подключение за минуту.\n"
    if db.is_active(u):
        s += f"\n✅ Подписка активна до <b>{fmt_date(u['expires_at'])}</b>\n"
    s += "\n<b>Выберите действие</b>"
    return s


def main_kb(u):
    rows = []
    if config.TRIAL_ENABLED:
        rows.append([btn("🎁 Пробная подписка", "trialinfo", style="success", icon="gift")])
    rows.append([btn("💳 Тарифы", "plans", style="primary", icon="card"), btn("🔑 Мой ключ", "key", icon="key")])
    rows.append([btn(f"⚡  {fancy_brand()}  ⚡", "about", style="primary", icon="bolt")])      # баннер-кнопка
    rows.append([btn("❓ Помощь", "faq", icon="help"), btn("ℹ️ О сервисе", "about", icon="info")])
    if config.REF_ENABLED:
        rows.append([btn("👥 Реферальная программа", "ref", icon="users")])
    rows.append([btn("👤 Мой профиль", "profile", icon="user")])
    links = []
    if config.SUPPORT_URL:
        links.append(btn("💬 Поддержка ↗", url=config.SUPPORT_URL, icon="support"))
    rows.append(links)
    return kb(*rows)


def back_row(to="menu", text="← Назад"):
    return [btn(text, to, icon="back")]


# ───────────── пробная подписка ─────────────
def trial_text(u):
    head = f"<b>{emo('gift', '🎁')} Пробная подписка</b>\n\n"
    if db.trial_available(u):
        return head + (f"{config.TRIAL_DAYS} {plural_days(config.TRIAL_DAYS)} бесплатно, один раз на аккаунт.\n"
                       "Нажмите «Активировать», и бот сразу пришлёт ключ.")
    if db.is_active(u):
        return head + "У вас уже есть активная подписка. Ключ — в разделе «Мой ключ»."
    return head + "Вы уже использовали пробную подписку. Выберите тариф."


def trial_kb(u):
    if db.trial_available(u):
        first = btn("✅ Активировать", "trial", style="success", icon="gift")
    elif db.is_active(u):
        first = btn("🔑 Мой ключ", "key", icon="key")
    else:
        first = btn("💳 Тарифы", "plans", style="primary", icon="card")
    return kb([first], back_row())


# ───────────── о сервисе / FAQ ─────────────
def about_text():
    return (f"<b>{esc(config.BRAND)}</b> — VPN, который просто работает.\n\n"
            "⚡ Высокая скорость и стабильное соединение\n"
            "🔓 Доступ к нужным сайтам и сервисам\n"
            "🔑 Ключ приходит сразу после оплаты\n"
            "📲 Подключение за минуту через приложение Happ\n"
            "🎁 Пробная подписка для новых пользователей")


def faq_text():
    return ("<b>❓ Частые вопросы</b>\n\n"
            "<b>Что такое ключ?</b>\nЭто ссылка вашей подписки. Её нужно один раз добавить в приложение Happ.\n\n"
            "<b>Не подключается</b>\nВ Happ обновите подписку (кнопка обновления рядом с ней), выберите другой сервер, "
            "перезапустите приложение. Если не помогло — напишите в поддержку.\n\n"
            "<b>Как продлить?</b>\nОткройте «Тарифы» и оплатите — новый срок прибавится к текущему, ключ остаётся прежним.\n\n"
            f"<b>Пробный период</b>\nДоступен один раз на аккаунт: {config.TRIAL_DAYS} {plural_days(config.TRIAL_DAYS)} бесплатно.")


# ───────────── тарифы ─────────────
def plans_text():
    s = f"<b>{emo('card', '💳')} Тарифы {esc(config.BRAND)}</b>\n\n"
    for p in config.PLANS:
        line = f"• <b>{esc(p['title'])}</b> — {p['price_rub']} ₽"
        if p.get("badge"):
            line += f"  {esc(p['badge'])}"
        s += line + "\n"
    s += "\nВыберите срок подписки 👇"
    return s


def plans_kb():
    rows = []
    for p in config.PLANS:
        label = f"{p['title']} — {p['price_rub']} ₽"
        if p.get("badge"):
            label += f"  {p['badge']}"
        rows.append([btn(label, f"plan:{p['id']}", style="primary", icon="card")])
    rows.append(back_row())
    return kb(*rows)


def methods_text(plan):
    return (f"<b>{esc(plan['title'])}</b> · {plan['days']} {plural_days(plan['days'])}\n\n"
            "Выберите способ оплаты 👇")


def methods_kb(plan):
    rows = []
    m = pay_methods()
    if "stars" in m:
        rows.append([btn(f"⭐ Telegram Stars — {plan['price_stars']} ⭐", f"pay:stars:{plan['id']}", style="success", icon="star")])
    if "manual" in m:
        rows.append([btn(f"💳 Карта / СБП — {plan['price_rub']} ₽", f"pay:manual:{plan['id']}", style="primary", icon="card")])
    if "crypto" in m:
        rows.append([btn(f"🪙 Крипта — {plan['price_usdt']} {config.CRYPTOBOT_ASSET}", f"pay:crypto:{plan['id']}", icon="crypto")])
    if not rows:
        rows.append([btn("Оплата временно недоступна", "plans")])
    rows.append(back_row("plans"))
    return kb(*rows)


# ───────────── ключ / инструкции ─────────────
PLATFORMS = {
    "ios": ("🍎 iPhone / iPad", "Установите приложение <b>Happ</b> из App Store."),
    "android": ("🤖 Android", "Установите приложение <b>Happ</b> из Google Play."),
    "windows": ("🪟 Windows", "Скачайте и установите <b>Happ</b> для Windows."),
    "mac": ("🍏 macOS", "Установите <b>Happ</b> для macOS."),
    "linux": ("🐧 Linux", "Скачайте <b>Happ</b> для Linux."),
    "tv": ("📺 Android TV", "Установите <b>Happ</b> на ТВ из магазина приложений."),
}


def happ_url(key):
    if config.HAPP_REDIRECT_URL and key:
        from urllib.parse import quote
        return config.HAPP_REDIRECT_URL + quote(key, safe="")
    return None


def key_text(u):
    if not db.is_active(u):
        return (f"<b>{emo('key', '🔑')} Подписка не активна</b>\n\n"
                "Чтобы получить ключ, активируйте пробный период или выберите тариф.")
    key = u.get("key") or db.pick_key(u["id"])
    left = days_left(u["expires_at"])
    return (f"<b>{emo('key', '🔑')} Ваша подписка активна</b>\n"
            f"До <b>{fmt_date(u['expires_at'])}</b> · осталось {left} {plural_days(left)}\n\n"
            "Ваш ключ — нажмите на него, чтобы скопировать:\n"
            f"<code>{esc(key or 'ключ не настроен')}</code>\n\n"
            "Дальше: установите Happ → «+» → «Вставить из буфера обмена».")


def key_kb(u):
    rows = []
    if db.is_active(u):
        url = happ_url(u.get("key"))
        if url:
            rows.append([btn("📲 Добавить в Happ в 1 клик", url=url, style="success", icon="bolt")])
        # иконки платформ — только здесь и только при активной подписке
        rows.append([btn("🍎", "guide:ios", icon="apple"), btn("🤖", "guide:android", icon="android"),
                     btn("🪟", "guide:windows", icon="windows"), btn("🍏", "guide:mac", icon="mac")])
        rows.append([btn("🐧", "guide:linux", icon="linux"), btn("📺", "guide:tv", icon="tv")])
        rows.append([btn("💳 Продлить", "plans", icon="card")])
    else:
        if db.trial_available(u):
            rows.append([btn("🎁 Пробная подписка", "trialinfo", style="success", icon="gift")])
        rows.append([btn("💳 Тарифы", "plans", style="primary", icon="card")])
    rows.append(back_row())
    return kb(*rows)


def guide_text(p, u):
    title, first = PLATFORMS[p]
    s = (f"<b>{title}</b>\n\n"
         f"<b>1.</b> {first}\n"
         "<b>2.</b> В боте откройте «🔑 Мой ключ» и скопируйте ключ (нажмите на него).\n"
         "<b>3.</b> В Happ нажмите <b>«+»</b> → <b>«Вставить из буфера обмена»</b> — подписка добавится.\n"
         "<b>4.</b> Выберите сервер и нажмите большую кнопку подключения. Готово! 🎉\n")
    if p == "tv":
        s += "\n💡 На ТВ ссылку проще всего перенести с телефона или вставить через пульт/клавиатуру."
    if not db.is_active(u):
        s += "\n⚠️ Ключа пока нет — возьмите пробный период или тариф."
    return s


def guide_kb(p, u):
    rows = [[btn("⬇️ Скачать Happ", url=config.HAPP_LINKS.get(p, "https://www.happ.su/main"), style="primary", icon="shield")]]
    url = happ_url(u.get("key")) if db.is_active(u) else None
    if url:
        rows.append([btn("📲 Добавить в Happ в 1 клик", url=url, style="success", icon="bolt")])
    rows.append([btn("🍎", "guide:ios", icon="apple"), btn("🤖", "guide:android", icon="android"),
                 btn("🪟", "guide:windows", icon="windows")])
    rows.append([btn("🍏", "guide:mac", icon="mac"), btn("🐧", "guide:linux", icon="linux"), btn("📺", "guide:tv", icon="tv")])
    rows.append([btn("🔑 Мой ключ", "key", icon="key")])
    rows.append(back_row())
    return kb(*rows)


# ───────────── профиль / рефералка ─────────────
def profile_text(u):
    st = "✅ активна" if db.is_active(u) else "❌ не активна"
    s = (f"<b>{emo('user', '👤')} Мой профиль</b>\n\n"
         f"ID: <code>{u['id']}</code>\n"
         f"Подписка: {st}\n")
    if u["expires_at"]:
        s += f"{'Действует до' if db.is_active(u) else 'Закончилась'}: <b>{fmt_date(u['expires_at'])}</b>\n"
    s += f"Пробный период: {'использован' if u['trial_used'] else 'доступен' if config.TRIAL_ENABLED else 'отключён'}\n"
    if config.REF_ENABLED:
        s += f"Приглашено друзей: {db.referrals_count(u['id'])} (оплатили: {db.referrals_paid(u['id'])})"
    return s


def profile_kb():
    return kb([btn("🔑 Мой ключ", "key", icon="key"), btn("💳 Тарифы", "plans", style="primary", icon="card")], back_row())


def ref_text(u, username):
    link = f"https://t.me/{username}?start=ref_{u['id']}"
    return (f"<b>{emo('users', '👥')} Реферальная программа</b>\n\n"
            f"Приглашайте друзей и получайте <b>+{config.REF_BONUS_DAYS} {plural_days(config.REF_BONUS_DAYS)}</b> "
            "подписки за каждого, кто оплатит свой первый тариф.\n\n"
            f"Ваша ссылка:\n<code>{link}</code>\n\n"
            f"Приглашено: <b>{db.referrals_count(u['id'])}</b> · оплатили: <b>{db.referrals_paid(u['id'])}</b>")


def ref_kb(u, username):
    link = f"https://t.me/{username}?start=ref_{u['id']}"
    from urllib.parse import quote
    share = f"https://t.me/share/url?url={quote(link, safe='')}&text={quote(config.BRAND + ' — быстрый VPN, попробуй бесплатно 🛡')}"
    return kb([btn("📤 Поделиться ссылкой", url=share, style="success", icon="users")], back_row())
