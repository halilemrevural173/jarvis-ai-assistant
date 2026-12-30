# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Web/Mobil panel için canlı telemetri toplayıcı + tek tık rutin API yardımcısı."""

from typing import Any, Dict


def collect_telemetry() -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    try:
        from sys_monitor import get_system_stats
        data["system"] = get_system_stats()
    except Exception:
        data["system"] = {}

    try:
        from context_watcher import get_current_context
        data["context"] = get_current_context()
    except Exception:
        data["context"] = {"title": "-", "category": "-", "focus_mode": "kapalı"}

    try:
        from timer_reminder import list_timers
        data["timers"] = list_timers()
    except Exception:
        data["timers"] = "Aktif sayaç yok."

    try:
        from wake_word import is_wake_listening
        data["wake_listening"] = bool(is_wake_listening())
    except Exception:
        data["wake_listening"] = False

    return data


if __name__ == "__main__":
    import json
    print(json.dumps(collect_telemetry(), ensure_ascii=False, indent=2))
