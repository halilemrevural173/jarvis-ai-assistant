# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Merkezi Sinir Sistemi: Thread-Safe Pub-Sub Olay Yolu (sıfır API)."""

import datetime
import threading
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

Handler = Callable[[Dict[str, Any]], Any]


class EventBus:
    def __init__(self, max_history: int = 200) -> None:
        self._lock = threading.RLock()
        self._subs: Dict[str, List[Handler]] = {}
        self._history: Deque[Dict[str, Any]] = deque(maxlen=max_history)

    def subscribe(self, topic: str, handler: Handler) -> None:
        t = (topic or "*").strip().lower()
        with self._lock:
            handlers = self._subs.setdefault(t, [])
            if handler not in handlers:
                handlers.append(handler)

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        t = (topic or "*").strip().lower()
        with self._lock:
            if t in self._subs and handler in self._subs[t]:
                self._subs[t].remove(handler)

    def publish(self, topic: str, payload: Optional[Dict[str, Any]] = None, source: str = "core") -> Dict[str, Any]:
        t = (topic or "unknown").strip().lower()
        event: Dict[str, Any] = {
            "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "topic": t,
            "source": source,
            "payload": payload or {},
        }
        with self._lock:
            self._history.append(event)
            targets = list(self._subs.get(t, [])) + list(self._subs.get("*", []))

        errors: List[str] = []
        for fn in targets:
            try:
                fn(event)
            except Exception as exc:
                errors.append(f"{getattr(fn, '__name__', 'handler')}: {exc}")
        if errors:
            event["handler_errors"] = errors
        return event

    def get_history(self, topic: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        with self._lock:
            items = list(self._history)
        if topic:
            t = topic.strip().lower()
            items = [e for e in items if e["topic"] == t]
        return items[-max(1, limit):]

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            topics = {k: len(v) for k, v in self._subs.items() if v}
            return {
                "topics": topics,
                "subscriber_count": sum(topics.values()),
                "history_size": len(self._history),
            }


# Global tekil sinir sistemi örneği
BUS = EventBus()


def emit(topic: str, payload: Optional[Dict[str, Any]] = None, source: str = "core") -> Dict[str, Any]:
    return BUS.publish(topic, payload=payload, source=source)


def on(topic: str, handler: Handler) -> None:
    BUS.subscribe(topic, handler)


def format_bus_status() -> str:
    st = BUS.stats()
    lines = [
        "Olay Yolu (Event Bus) Durumu:",
        f"- Aktif kanal (topic): {len(st['topics'])} | Toplam dinleyici: {st['subscriber_count']} | Geçmiş kayıt: {st['history_size']}",
    ]
    recent = BUS.get_history(limit=5)
    if recent:
        lines.append("- Son olaylar:")
        for e in recent:
            lines.append(f"  * [{e['ts']}] {e['topic']} ({e['source']})")
    return "\n".join(lines)


if __name__ == "__main__":
    received: List[Tuple[str, Dict[str, Any]]] = []

    def _demo_listener(evt: Dict[str, Any]) -> None:
        received.append((evt["topic"], evt["payload"]))

    on("sistem.basladi", _demo_listener)
    emit("sistem.basladi", {"surum": "v35.10"}, source="self_test")
    assert len(received) == 1, "EventBus dinleyici testi basarisiz!"
    print("[OK] event_bus.py test edildi ve hazir!")
    print(format_bus_status())
