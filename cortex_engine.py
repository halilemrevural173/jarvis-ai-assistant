# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Otonom Karar & Öncelik Motoru (Yürütücü Korteks, sıfır API)."""

import datetime
import re
from typing import Any, Dict, List

_SUBSCRIBED = False
_RECENT_EVENTS = 0
_LAST_DECISION: Dict[str, Any] = {}


def _on_any_event(event: Dict[str, Any]) -> None:
    global _RECENT_EVENTS
    _RECENT_EVENTS += 1


def attach_to_event_bus() -> bool:
    global _SUBSCRIBED
    if _SUBSCRIBED:
        return True
    try:
        from event_bus import on
        on("*", _on_any_event)
        _SUBSCRIBED = True
        return True
    except Exception:
        return False


def _extract_percent(text: str, default: int = 0) -> int:
    m = re.search(r"(\d+)\s*%", str(text or ""))
    return int(m.group(1)) if m else default


def evaluate_state() -> Dict[str, Any]:
    """Sistem, bağlam ve olay yoğunluğunu analiz edip öncelikli karar üretir."""
    attach_to_event_bus()
    sys_info: Dict[str, Any] = {}
    ctx_info: Dict[str, Any] = {}

    try:
        from telemetry_api import collect_telemetry
        data = collect_telemetry()
        sys_info = data.get("system", {})
        ctx_info = data.get("context", {})
    except Exception:
        pass

    ram_pct = _extract_percent(sys_info.get("ram", ""), default=0)
    bat_str = str(sys_info.get("battery", ""))
    bat_pct = _extract_percent(bat_str, default=100)
    on_battery = "priz" not in bat_str.lower() and "şarj" not in bat_str.lower()

    category = str(ctx_info.get("category", "bilinmiyor")).lower()
    focus_on = str(ctx_info.get("focus_mode", "kapalı")).lower() == "açık"

    focus_score = 70
    if "çalışma" in category:
        focus_score += 20
    elif "dikkat" in category:
        focus_score -= 35
    if focus_on:
        focus_score += 10
    focus_score = max(0, min(100, focus_score))

    alerts: List[str] = []
    priority_action = "Rutin izlemeye devam et."
    mood = "normal"

    if on_battery and bat_pct <= 20:
        alerts.append(f"Pil kritik seviyede (%{bat_pct}).")
        priority_action = "Bilgisayarı şarja tak ve arka plan işlerini azalt."
        mood = "alert"
    elif ram_pct >= 85:
        alerts.append(f"RAM kullanımı yüksek (%{ram_pct}).")
        priority_action = "Gereksiz sekme/uygulamaları kapat."
        mood = "alert"
    elif "dikkat" in category and focus_on:
        alerts.append("Odak modu açıkken dikkat dağıtıcı pencere aktif.")
        priority_action = "Çalışma penceresine dön."
        mood = "focused"
    elif "çalışma" in category and not focus_on:
        priority_action = "Çalışma ortamındasın; istersen 'odak modunu aç' diyebilirsin."
        mood = "happy"

    decision: Dict[str, Any] = {
        "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "focus_score": focus_score,
        "ram_pct": ram_pct,
        "battery_pct": bat_pct,
        "on_battery": on_battery,
        "events_seen": _RECENT_EVENTS,
        "mood": mood,
        "alerts": alerts,
        "priority_action": priority_action,
    }
    _LAST_DECISION.clear()
    _LAST_DECISION.update(decision)

    try:
        from event_bus import emit
        emit("cortex.decision", payload={"mood": mood, "focus_score": focus_score}, source="cortex_engine")
    except Exception:
        pass

    return decision


def format_cortex_report() -> str:
    d = evaluate_state()
    lines = [
        "Yürütücü Korteks (Cortex Engine) Raporu:",
        f"- Odak Skoru: {d['focus_score']}/100 | RAM: %{d['ram_pct']} | Pil: %{d['battery_pct']}",
        f"- İzlenen Olay Sayısı: {d['events_seen']} | Önerilen Ruh Hali: {d['mood']}",
        f"- Öncelikli Karar: {d['priority_action']}",
    ]
    if d["alerts"]:
        lines.append("- Uyarılar:")
        for a in d["alerts"]:
            lines.append(f"  * {a}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_cortex_report())