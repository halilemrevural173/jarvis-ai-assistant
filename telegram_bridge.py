# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Sıfır bağımlılık Telegram Bot uzaktan bildirim & komut köprüsü."""

import json
import os
import urllib.parse
import urllib.request
from typing import Optional, Tuple

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()


def is_configured() -> bool:
    return bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)


def send_telegram_message(text: str, chat_id: Optional[str] = None) -> Tuple[bool, str]:
    """Telegram üzerinden bildirim/mesaj gönderir."""
    token = TELEGRAM_BOT_TOKEN
    target = (chat_id or TELEGRAM_CHAT_ID).strip()
    if not token or not target:
        return False, "Telegram ayarları (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID) henüz tanımlı değil."
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": target, "text": text}).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if payload.get("ok"):
            return True, "Telegram mesajı gönderildi."
        return False, f"Telegram API hatası: {payload}"
    except Exception as exc:
        return False, f"Telegram gönderim hatası: {exc}"


if __name__ == "__main__":
    if is_configured():
        print("[OK] telegram_bridge.py yapilandirilmis ve hazir.")
    else:
        print("[BILGI] TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID henuz tanimli degil; kopru pasif bekliyor.")
