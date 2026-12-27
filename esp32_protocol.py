# -*- coding: utf-8 -*-
"""ESP32 robot gövdesi ve uzak uydu düğüm için standart JSON durum protokolü."""

import json
import time
from collections import deque
from typing import Any, Deque, Dict, List

import settings as _settings

_CMD_QUEUE: Deque[Dict[str, Any]] = deque(maxlen=50)
_LAST_SNAPSHOT: Dict[str, Any] = {}


def build_state_packet() -> Dict[str, Any]:
    return {
        "type": "state",
        "ts": int(time.time()),
        "mood": str(_settings.get_state("eye_mood") or "normal"),
        "speaking": bool(_settings.get_state("is_speaking")),
        "oled": bool(_settings.get_state("oled_eyes_enabled")),
        "silent": bool(_settings.get_state("silent_mode")),
    }


def enqueue_command(cmd: str, **params: Any) -> Dict[str, Any]:
    pkt = {"type": "cmd", "ts": int(time.time()), "cmd": cmd, "params": params}
    _CMD_QUEUE.append(pkt)
    return pkt


def pop_commands(limit: int = 10) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for _ in range(min(limit, len(_CMD_QUEUE))):
        out.append(_CMD_QUEUE.popleft())
    return out


def state_packet_if_changed() -> str:
    """Sadece durum değiştiğinde JSON string döndürür (seri port / WS trafiğini azaltır)."""
    global _LAST_SNAPSHOT
    pkt = build_state_packet()
    sig = {k: v for k, v in pkt.items() if k != "ts"}
    if sig == _LAST_SNAPSHOT:
        return ""
    _LAST_SNAPSHOT = sig
    return json.dumps(pkt, ensure_ascii=False)
