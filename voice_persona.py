# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Duygu Tonlu & Bağlama Duyarlı Ses Katmanı (sıfır API)."""

import datetime
from typing import Any, Dict

PERSONAS: Dict[str, Dict[str, Any]] = {
    "normal":  {"rate": 175, "volume": 0.90, "prefix": "", "suffix": ""},
    "focused": {"rate": 185, "volume": 0.65, "prefix": "Kısa not: ", "suffix": ""},
    "happy":   {"rate": 180, "volume": 0.95, "prefix": "Harika! ", "suffix": ""},
    "alert":   {"rate": 200, "volume": 1.00, "prefix": "Dikkat! ", "suffix": ""},
    "tired":   {"rate": 150, "volume": 0.55, "prefix": "", "suffix": " Biraz dinlenmeni öneririm."},
}

_ACTIVE_MOOD = "normal"
_SUBSCRIBED = False


def _on_bus_event(event: Dict[str, Any]) -> None:
    global _ACTIVE_MOOD
    topic = str(event.get("topic", "")).lower()
    payload = event.get("payload") or {}
    if topic == "cortex.decision" and payload.get("mood") in PERSONAS:
        _ACTIVE_MOOD = str(payload["mood"])
    elif topic == "swarm.finished":
        _ACTIVE_MOOD = "happy"


def attach_to_event_bus() -> bool:
    global _SUBSCRIBED
    if _SUBSCRIBED:
        return True
    try:
        from event_bus import on
        on("*", _on_bus_event)
        _SUBSCRIBED = True
        return True
    except Exception:
        return False


def get_voice_profile(mood: str = "") -> Dict[str, Any]:
    attach_to_event_bus()
    key = (mood or _ACTIVE_MOOD or "normal").strip().lower()
    prof = dict(PERSONAS.get(key, PERSONAS["normal"]))
    prof["mood"] = key if key in PERSONAS else "normal"

    hour = datetime.datetime.now().hour
    night_mode = hour >= 23 or hour < 7
    if night_mode:
        prof["volume"] = min(prof["volume"], 0.45)
        prof["rate"] = min(prof["rate"], 165)
    prof["night_mode"] = night_mode
    return prof


def style_speech(text: str, mood: str = "") -> Dict[str, Any]:
    prof = get_voice_profile(mood)
    clean = (text or "").strip()
    styled = f"{prof['prefix']}{clean}{prof['suffix']}".strip()
    return {"text": styled, "profile": prof}


def format_voice_status() -> str:
    p = get_voice_profile()
    return (
        "Duygu Tonlu Ses Katmanı (Voice Persona):\n"
        f"- Aktif mod: {p['mood']} | Gece modu: {'açık' if p['night_mode'] else 'kapalı'}\n"
        f"- Hız (rate): {p['rate']} | Ses (volume): {p['volume']:.2f}\n"
        f"- Event Bus bağlantısı: {'aktif' if _SUBSCRIBED else 'pasif'}"
    )


if __name__ == "__main__":
    print(format_voice_status())
    print(style_speech("Pil seviyesi düşük.", mood="alert"))