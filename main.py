# -*- coding: utf-8 -*-
"""Astra VPN bot — точка входа. Запуск: python main.py"""
import logging
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import config
from bot import db, handlers, scheduler
from bot.api import TG, TGError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("astra")


def setup_profile(tg):
    """Оформление бота: команды, описание, кнопка меню слева от поля ввода."""
    tg.safe("setMyCommands", commands=[
        {"command": "start", "description": "Главное меню"},
        {"command": "key", "description": "Мой ключ"},
        {"command": "buy", "description": "Тарифы"},
        {"command": "help", "description": "Помощь"}])
    tg.safe("setMyDescription", description=config.BOT_DESCRIPTION)
    tg.safe("setMyShortDescription", short_description=config.BOT_SHORT_DESCRIPTION)
    tg.safe("setMyName", name=config.BRAND)
    tg.safe("setChatMenuButton", menu_button={"type": "commands"})


def main():
    if "PASTE_BOT_TOKEN" in config.BOT_TOKEN:
        sys.exit("Откройте config.py и впишите BOT_TOKEN (токен от @BotFather).")
    db.init()
    tg = TG(config.BOT_TOKEN)
    try:
        me = tg.call("getMe")
    except TGError as e:
        sys.exit(f"Не удалось подключиться к Telegram: {e}")
    handlers.init(tg, me["username"])
    tg.safe("deleteWebhook", drop_pending_updates=False)
    setup_profile(tg)
    threading.Thread(target=scheduler.loop, daemon=True).start()
    log.info("Бот @%s запущен. Остановить: Ctrl+C", me["username"])

    pool = ThreadPoolExecutor(max_workers=config.WORKERS)
    offset = None
    while True:
        try:
            updates = tg.call("getUpdates", offset=offset, timeout=50, _timeout=70,
                              allowed_updates=["message", "callback_query", "pre_checkout_query"])
        except TGError as e:
            log.warning("getUpdates: %s", e)
            time.sleep(3)
            continue
        for upd in updates:
            offset = upd["update_id"] + 1
            pool.submit(handlers.handle_update, upd)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
