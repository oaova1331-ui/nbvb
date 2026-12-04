# -*- coding: utf-8 -*-
"""Тонкая обёртка над Telegram Bot API (только requests)."""
import json
import logging
import time

import requests

log = logging.getLogger("astra.api")


class TGError(Exception):
    def __init__(self, method, code, desc):
        super().__init__(f"{method}: {code} {desc}")
        self.method, self.code, self.desc = method, code, desc


def _strip_markup(markup):
    """Убирает новые поля кнопок (style / icon_custom_emoji_id) — запасной вариант, если API их не принял."""
    if not isinstance(markup, dict):
        return markup
    out = {"inline_keyboard": []}
    for row in markup.get("inline_keyboard", []):
        out["inline_keyboard"].append(
            [{k: v for k, v in b.items() if k not in ("style", "icon_custom_emoji_id")} for b in row])
    return out


class TG:
    def __init__(self, token):
        self.token = token
        self.base = f"https://api.telegram.org/bot{token}/"
        self.s = requests.Session()
        self.s.mount("https://", requests.adapters.HTTPAdapter(pool_connections=20, pool_maxsize=20))

    def call(self, method, files=None, _timeout=40, _retry=True, **params):
        data = {}
        for k, v in params.items():
            if v is None:
                continue
            if isinstance(v, bool):
                data[k] = "true" if v else "false"
            else:
                data[k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
        try:
            r = self.s.post(self.base + method, data=data, files=files, timeout=_timeout)
            j = r.json()
        except (requests.RequestException, ValueError) as e:
            raise TGError(method, 0, f"network: {e}")
        if j.get("ok"):
            return j["result"]
        code, desc = j.get("error_code", 0), j.get("description", "")
        if code == 429 and _retry:
            time.sleep(j.get("parameters", {}).get("retry_after", 2) + 0.5)
            return self.call(method, files=files, _timeout=_timeout, _retry=False, **params)
        low = desc.lower()
        if code == 400 and _retry and "reply_markup" in params and (
                "style" in low or "icon_custom_emoji" in low or "emoji" in low):
            log.warning("Кнопки со стилем/иконкой не приняты (%s) — повтор без них", desc)
            params["reply_markup"] = _strip_markup(params["reply_markup"])
            return self.call(method, files=files, _timeout=_timeout, _retry=False, **params)
        raise TGError(method, code, desc)

    # короткие помощники
    def send(self, chat_id, text, kb=None, **kw):
        return self.call("sendMessage", chat_id=chat_id, text=text, parse_mode="HTML",
                         reply_markup=kb, link_preview_options={"is_disabled": True}, **kw)

    def safe(self, method, **kw):
        """Вызов, который не бросает исключение (для необязательных действий)."""
        try:
            return self.call(method, **kw)
        except TGError as e:
            log.info("ignored %s", e)
            return None
