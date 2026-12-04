# -*- coding: utf-8 -*-
"""
Создаёт в Telegram от имени вашего бота:
  1) набор стикеров Astra VPN (можно показывать клиентам / добавить себе);
  2) набор кастомных эмодзи для иконок на кнопках меню — и записывает их ID в assets/icon_ids.json.
Запуск (после заполнения config.py и того, как вы нажали /start у бота):  python tools/make_stickers.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import config                                  # noqa: E402
from bot.api import TG, TGError                # noqa: E402

STICKERS = {"logo": "🛡", "hello": "👋", "gift": "🎁", "ok": "✅", "key": "🔑", "fast": "⚡", "sad": "😔"}
EMOJI = {"shield": "🛡", "gift": "🎁", "card": "💳", "key": "🔑", "user": "👤", "bolt": "⚡", "apple": "🍎",
         "android": "🤖", "windows": "🪟", "mac": "🍏", "linux": "🐧", "tv": "📺", "help": "❓", "info": "ℹ️",
         "users": "👥", "back": "⬅️", "support": "💬", "globe": "🌐", "star": "⭐", "crypto": "🪙"}


def create(tg, owner, name, title, items, folder, ext, kind):
    files, stickers = {}, []
    for key, emoji in items.items():
        fld = f"f_{key}"
        files[fld] = (f"{key}.{ext}", open(os.path.join(ROOT, "assets", folder, f"{key}.{ext}"), "rb"))
        stickers.append({"sticker": f"attach://{fld}", "format": "static", "emoji_list": [emoji]})
    params = dict(user_id=owner, name=name, title=title, stickers=stickers)
    if kind == "custom_emoji":
        params["sticker_type"] = "custom_emoji"
    try:
        tg.call("createNewStickerSet", files=files, _timeout=120, **params)
        print(f"✅ создан набор: https://t.me/{'addemoji' if kind == 'custom_emoji' else 'addstickers'}/{name}")
    except TGError as e:
        if "occupied" in e.desc.lower() or "already" in e.desc.lower():
            print(f"ℹ️ набор {name} уже существует — использую его")
        else:
            raise
    finally:
        for f in files.values():
            f[1].close()


def main():
    if "PASTE_BOT_TOKEN" in config.BOT_TOKEN:
        sys.exit("Сначала впишите BOT_TOKEN в config.py")
    tg = TG(config.BOT_TOKEN)
    owner = config.ADMIN_IDS[0]
    uname = tg.call("getMe")["username"].lower()
    try:
        create(tg, owner, f"astra_vpn_by_{uname}", "Astra VPN", STICKERS, "stickers", "webp", "regular")
        emoji_set = f"astra_icons_by_{uname}"
        create(tg, owner, emoji_set, "Astra VPN Icons", EMOJI, "emoji", "png", "custom_emoji")
        st = tg.call("getStickerSet", name=emoji_set)
    except TGError as e:
        sys.exit(f"Ошибка: {e}\nПроверьте, что вы (ADMIN_IDS[0]) нажали /start у бота.")
    ids = {}
    for name, sticker in zip(EMOJI.keys(), st["stickers"]):
        ids[name] = sticker["custom_emoji_id"]
    with open(os.path.join(ROOT, "assets", "icon_ids.json"), "w", encoding="utf-8") as f:
        json.dump(ids, f, indent=2)
    print(f"✅ ID иконок записаны в assets/icon_ids.json ({len(ids)} шт.). Перезапустите бота.")


if __name__ == "__main__":
    main()
