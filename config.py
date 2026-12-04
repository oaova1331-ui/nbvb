# -*- coding: utf-8 -*-
"""
================  ASTRA VPN BOT — ВСЕ НАСТРОЙКИ ЗДЕСЬ  ================
Меняйте только значения справа от "=". Перезапустите бота после правок.
"""
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))

# ─── 1. ОБЯЗАТЕЛЬНО ЗАПОЛНИТЬ ─────────────────────────────────────────
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip() or "PASTE_BOT_TOKEN"   # переменная на хостинге
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").replace(",", " ").split()]

# ─── 2. БРЕНД ─────────────────────────────────────────────────────────
BRAND = "Astra VPN"
SUPPORT_URL = "https://t.me/fuckrizer"      # ссылка на поддержку (можно и @ник — бот сам преобразует)
CHANNEL_URL = ""                                  # ссылка на канал, можно оставить пустым
BOT_DESCRIPTION = "Astra VPN — быстрый и безопасный VPN. Пробный период, оплата в пару кликов, ключ приходит мгновенно."
BOT_SHORT_DESCRIPTION = "Astra VPN — быстрый VPN по подписке 🛡"

# ─── 3. КЛЮЧИ (ссылки подписки) ───────────────────────────────────────
# Бот выдаёт ключ при покупке и при активации пробного периода.
# Можно добавить несколько ключей — они будут раздаваться по кругу (поровну между клиентами).
SUBSCRIPTION_KEYS = os.environ.get("SUBSCRIPTION_KEYS", "").replace(",", " ").split()

# ─── 4. ПРОБНЫЙ ПЕРИОД ────────────────────────────────────────────────
TRIAL_ENABLED = True
TRIAL_DAYS = 3                                    # сколько дней пробный период (1 раз на аккаунт)

# ─── 5. ТАРИФЫ ────────────────────────────────────────────────────────
# id — латиницей без пробелов; days — срок; price_rub — цена картой/СБП;
# price_stars — цена в Telegram Stars (⭐); price_usdt — цена в крипте (USDT).
PLANS = [
    {"id": "m1",  "title": "1 месяц",   "days": 30,  "price_rub": 149,  "price_stars": 100, "price_usdt": 1.7,  "badge": ""},
    {"id": "m3",  "title": "3 месяца",  "days": 90,  "price_rub": 399,  "price_stars": 270, "price_usdt": 4.5,  "badge": "🔥 -10%"},
    {"id": "m6",  "title": "6 месяцев", "days": 180, "price_rub": 699,  "price_stars": 470, "price_usdt": 8.0,  "badge": "🔥 -20%"},
    {"id": "m12", "title": "12 месяцев", "days": 365, "price_rub": 1190, "price_stars": 800, "price_usdt": 13.0, "badge": "⭐ Выгодно"},
]

# ─── 6. СПОСОБЫ ОПЛАТЫ ────────────────────────────────────────────────
# 6.1 Telegram Stars — полностью автоматически, ничего подключать не надо.
PAY_STARS = True

# 6.2 Карта / СБП вручную: клиент переводит и присылает скриншот, админ нажимает «Подтвердить».
PAY_MANUAL = True
MANUAL_REQUISITES = os.environ.get("MANUAL_REQUISITES", "").replace("\\n", "\n")

PAY_MANUAL = PAY_MANUAL and bool(MANUAL_REQUISITES)

# 6.3 Крипта через @CryptoBot (автоматически). Токен: @CryptoBot → Crypto Pay → Create App → API Token.
CRYPTOBOT_TOKEN = os.environ.get("CRYPTOBOT_TOKEN", "")                              # пусто = способ выключен
CRYPTOBOT_ASSET = "USDT"
CRYPTOBOT_API = "https://pay.crypto.bot/api"      # для теста: https://testnet-pay.crypto.bot/api

# ─── 7. РЕФЕРАЛКА ─────────────────────────────────────────────────────
REF_ENABLED = True
REF_BONUS_DAYS = 7                                # дней в подарок пригласившему, когда друг оплатил первую подписку

# ─── 8. НАПОМИНАНИЯ ───────────────────────────────────────────────────
REMIND_ENABLED = True                             # предупреждать за сутки до конца и после окончания

# ─── 9. HAPP (приложение-клиент) ──────────────────────────────────────
# Ссылки на скачивание. Проверьте их перед запуском и при необходимости замените.
HAPP_LINKS = {
    "ios":     "https://apps.apple.com/app/happ-proxy-utility/id6504287215",
    "android": "https://play.google.com/store/apps/details?id=com.happproxy",
    "windows": "https://www.happ.su/main",
    "mac":     "https://apps.apple.com/app/happ-proxy-utility/id6504287215",
    "linux":   "https://www.happ.su/main",
    "tv":      "https://play.google.com/store/apps/details?id=com.happproxy",
}
# Кнопка «Добавить в Happ в 1 клик». Telegram не пускает ссылки happ:// напрямую, нужна страница-редирект.
# Файл site/open.html залейте на свой хостинг и укажите его адрес ниже.
# Пусто = кнопка не показывается (останется копирование ключа).
HAPP_REDIRECT_URL = ""                            # адрес страницы open.html с "?u=" на конце

# ─── 10. ВИД КНОПОК ───────────────────────────────────────────────────
# Цветные кнопки (синяя/зелёная/красная) — новая функция Bot API. Если у вас старый клиент, просто выключите.
BUTTON_STYLES = True
# Анимированные/кастомные иконки на кнопках (как на видео). Сначала запустите `python tools/make_stickers.py` —
# он создаст набор эмодзи Astra VPN и сам запишет ID в assets/icon_ids.json. Подхватится автоматически.
# Работает, если у владельца бота Telegram Premium. Без этого вместо иконки стоит обычный эмодзи.
ICON_IDS = {}                                     # можно вручную: {"gift": "5368324170671202286", ...}
try:
    with open(os.path.join(_HERE, "assets", "icon_ids.json"), encoding="utf-8") as _f:
        ICON_IDS = {**json.load(_f), **ICON_IDS}
except (OSError, ValueError):
    pass

# ─── 11. ТЕХНИЧЕСКОЕ ──────────────────────────────────────────────────
DB_PATH = os.environ.get("DB_PATH") or os.path.join(_HERE, "astra.db")
TZ_OFFSET_HOURS = 3                               # часовой пояс для дат в сообщениях (3 = МСК)
TZ_NAME = "МСК"
WORKERS = 8                                       # потоков обработки
