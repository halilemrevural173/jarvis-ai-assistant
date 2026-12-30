# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Fiziksel Robot / ESP32 / Sanal OLED Yüz Protokol Köprüsü (sıfır API)."""

import datetime
import json
from typing import Any, Dict, List

_LAST_STATE: Dict[str, Any] = {
    "mood": "normal",
    "eye": "idle",
    "speech": "",
    "motor": {"left": 0, "right": 0},
    "ts": "",
}
_PACKET_LOG: List[Dict[str, Any]] = []
_SUBSCRIBED = False

TOPIC_TO_EYE = {
    "swarm.started": ("thinking", "focused"),
    "swarm.analyzed": ("scanning", "curious"),
    "swarm.planned": ("thinking", "focused"),
    "swarm.step_done": ("blink", "happy"),
    "swarm.finished": ("happy", "mutlu"),
    "workspace.changed": ("look_left", "alert"),
    "rag.reindexed": ("blink", "happy"),
}


def build_packet(mood: str = "normal", eye: str = "idle", speech: str = "") -> Dict[str, Any]:
    pkt: Dict[str, Any] = {
        "proto": "jarvis-esp32-v1",
        "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mood": mood,
        "eye": eye,
        "speech": speech,
        "motor": {"left": 0, "right": 0},
    }
    _LAST_STATE.update(pkt)
    _PACKET_LOG.append(pkt)
    if len(_PACKET_LOG) > 50:
        _PACKET_LOG.pop(0)
    return pkt


def _on_bus_event(event: Dict[str, Any]) -> None:
    topic = event.get("topic", "")
    if topic in TOPIC_TO_EYE:
        eye, mood = TOPIC_TO_EYE[topic]
        build_packet(mood=mood, eye=eye, speech=topic)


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


def format_robot_bridge_status() -> str:
    attach_to_event_bus()
    return (
        "Robot / ESP32 Köprü Durumu:\n"
        f"- Event Bus bağlantısı: {'aktif' if _SUBSCRIBED else 'pasif'}\n"
        f"- Son ifade: mood={_LAST_STATE['mood']} | eye={_LAST_STATE['eye']}\n"
        f"- Üretilen paket sayısı: {len(_PACKET_LOG)}\n"
        f"- Son paket JSON: {json.dumps(_LAST_STATE, ensure_ascii=False)}"
    )


if __name__ == "__main__":
    attach_to_event_bus()
    from event_bus import emit
    emit("swarm.started", {"goal": "test"}, source="self_test")
    emit("swarm.finished", {"steps": 2}, source="self_test")
    print(format_robot_bridge_status())