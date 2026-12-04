# -*- coding: utf-8 -*-
"""Фоновые задачи: проверка крипто-платежей и напоминания о конце подписки."""
import logging
import time

import config
from bot import db, handlers, ui

log = logging.getLogger("astra.sched")


def tick():
    tg = handlers.tg
    try:
        handlers.crypto_poll()
    except Exception as e:
        log.error("crypto poll: %s", e)
    if not config.REMIND_ENABLED:
        return
    t = db.now()
    buy = ui.kb([ui.btn("💳 Продлить подписку", "plans", style="success", icon="card")])
    for u in db.q("SELECT * FROM users WHERE expires_at>? AND expires_at<=? AND notified_soon=0 AND banned=0",
                  (t, t + 86400), all_=True):
        db.q("UPDATE users SET notified_soon=1 WHERE id=?", (u["id"],), commit=True)
        tg.safe("sendMessage", chat_id=u["id"], parse_mode="HTML", reply_markup=buy,
                text=f"⏳ <b>Подписка заканчивается</b> {ui.fmt_date(u['expires_at'])}.\nПродлите заранее, чтобы не остаться без VPN.")
    for u in db.q("SELECT * FROM users WHERE expires_at>0 AND expires_at<=? AND notified_exp=0 AND banned=0", (t,), all_=True):
        db.q("UPDATE users SET notified_exp=1 WHERE id=?", (u["id"],), commit=True)
        handlers.send_sticker(u["id"], "sad")
        tg.safe("sendMessage", chat_id=u["id"], parse_mode="HTML", reply_markup=buy,
                text="😔 <b>Подписка закончилась.</b>\nПродлите её — и ключ снова заработает.")


def loop():
    while True:
        try:
            tick()
        except Exception:
            log.exception("scheduler")
        time.sleep(60)
