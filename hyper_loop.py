# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Hyper Loop: Tüm beyin katmanlarını tek canlı döngüde birleştiren Kalp Atışı (sıfır API)."""

import datetime
import threading
import time
from typing import Any, Dict

_LOCK = threading.Lock()
_STOP = threading.Event()
_THREAD: threading.Thread | None = None
_STATE: Dict[str, Any] = {
    "running": False,
    "interval": 30,
    "beats": 0,
    "last_beat": "-",
    "last_summary": "Henüz nabız atılmadı.",
}


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="hyper_loop")
    except Exception:
        pass


def beat_once() -> Dict[str, Any]:
    """Tek bir canlı kalp atışı çalıştırır."""
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    notes = []

    try:
        from cortex_engine import evaluate_state
        st = evaluate_state()
        notes.append(f"odak={st.get('focus_score', '?')}")
    except Exception:
        pass

    try:
        from habit_oracle import predict_for_hour
        pred = predict_for_hour()
        if pred.get("prediction"):
            notes.append(f"ongoru={pred['prediction']}")
    except Exception:
        pass

    try:
        from flight_recorder import attach_to_event_bus
        attach_to_event_bus()
    except Exception:
        pass

    summary = " | ".join(notes) if notes else "sistem stabil"
    with _LOCK:
        _STATE["beats"] = int(_STATE.get("beats", 0)) + 1
        _STATE["last_beat"] = ts
        _STATE["last_summary"] = summary
        snap = dict(_STATE)

    _emit_safe("hyper_loop.beat", {"beat": snap["beats"], "summary": summary, "ts": ts})
    return snap


def _worker(interval: int) -> None:
    while not _STOP.is_set():
        beat_once()
        _STOP.wait(max(5, int(interval)))
    with _LOCK:
        _STATE["running"] = False


def start_loop(interval: int = 30) -> str:
    global _THREAD
    with _LOCK:
        if _STATE.get("running") and _THREAD and _THREAD.is_alive():
            return f"Kalp atışı zaten çalışıyor ({_STATE['interval']}s aralık, {_STATE['beats']} nabız)."
        _STATE["interval"] = max(5, int(interval))
        _STATE["running"] = True
        _STOP.clear()
        _THREAD = threading.Thread(target=_worker, args=(_STATE["interval"],), daemon=True, name="JarvisHyperLoop")
        _THREAD.start()
    return f"Kalp atışı başlatıldı ({max(5, int(interval))} saniye aralıkla)."


def stop_loop() -> str:
    _STOP.set()
    with _LOCK:
        _STATE["running"] = False
    return "Kalp atışı durduruldu."


def get_status() -> Dict[str, Any]:
    with _LOCK:
        return dict(_STATE)


def format_loop_status() -> str:
    st = get_status()
    durum = "AKTİF" if st.get("running") else "PASİF"
    return (
        f"Kalp Atışı (Hyper Loop) Durumu: {durum}\n"
        f"- Aralık: {st.get('interval', 30)}s | Toplam nabız: {st.get('beats', 0)}\n"
        f"- Son nabız: {st.get('last_beat', '-')}\n"
        f"- Son özet: {st.get('last_summary', '-')}"
    )


if __name__ == "__main__":
    beat_once()
    print(format_loop_status())