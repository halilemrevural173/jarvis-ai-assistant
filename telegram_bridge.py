# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık Telegram Bot uzaktan bildirim & komut köprüsü."""

import json
import os
import urllib.error
import urllib.request
from typing import List, Optional, Tuple

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
MAX_MESSAGE_LEN = 4096


def _get_credentials(chat_id: Optional[str] = None) -> Tuple[str, str]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", TELEGRAM_BOT_TOKEN).strip()
    target = (chat_id or os.environ.get("TELEGRAM_CHAT_ID", TELEGRAM_CHAT_ID)).strip()
    return token, target


def _mask_token(msg: str, token: str) -> str:
    if token and token in msg:
        return msg.replace(token, "[TELEGRAM_TOKEN]")
    return msg


def _split_message(text: str, limit: int = MAX_MESSAGE_LEN) -> List[str]:
    if len(text) <= limit:
        return [text]
    chunks: List[str] = []
    rest = text
    while rest:
        if len(rest) <= limit:
            chunks.append(rest)
            break
        cut = rest.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = rest.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        chunks.append(rest[:cut])
        rest = rest[cut:].lstrip("\n")
    return chunks


def is_configured() -> bool:
    token, target = _get_credentials()
    return bool(token and target)


def send_telegram_message(text: str, chat_id: Optional[str] = None) -> Tuple[bool, str]:
    """Telegram üzerinden bildirim/mesaj gönderir (token maskeli ve 4096 karakter korumalı)."""
    token, target = _get_credentials(chat_id)
    if not token or not target:
        return False, "Telegram ayarları (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID) henüz tanımlı değil."
    body_text = (text or "").strip()
    if not body_text:
        return False, "Gönderilecek Telegram mesajı boş."

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    chunks = _split_message(body_text, MAX_MESSAGE_LEN)

    for idx, chunk in enumerate(chunks, start=1):
        data = json.dumps({"chat_id": target, "text": chunk}, ensure_ascii=False).encode("utf-8")
        try:
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if not payload.get("ok"):
                desc = _mask_token(str(payload.get("description", "API reddi")), token)
                return False, f"Telegram API hatası (parça {idx}/{len(chunks)}): {desc}"
        except urllib.error.HTTPError as exc:
            return False, f"Telegram HTTP hatası ({exc.code}, parça {idx}/{len(chunks)})."
        except Exception as exc:
            return False, f"Telegram gönderim hatası: {_mask_token(str(exc), token)}"

    if len(chunks) > 1:
        return True, f"Telegram mesajı gönderildi ({len(chunks)} parça)."
    return True, "Telegram mesajı gönderildi."


if __name__ == "__main__":
    if is_configured():
        print("[OK] telegram_bridge.py yapilandirilmis ve hazir.")
    else:
        print("[BILGI] TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID henuz tanimli degil; kopru pasif bekliyor.")