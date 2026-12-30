# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Kara Kutu / Flight Recorder: Canlı Trace & Performans İzleyici (sıfır API)."""

import datetime
import json
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TRACE_LOG = DATA_DIR / "flight_traces.jsonl"

_RING: Deque[Dict[str, Any]] = deque(maxlen=200)
_SUBSCRIBED = False


def _record_entry(entry: Dict[str, Any]) -> None:
    _RING.append(entry)
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with TRACE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _on_bus_event(event: Dict[str, Any]) -> None:
    entry = {
        "kind": "event",
        "ts": event.get("ts") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "name": event.get("topic", "unknown"),
        "source": event.get("source", "core"),
        "ms": 0.0,
        "ok": "handler_errors" not in event,
    }
    _record_entry(entry)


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


def trace_call(name: str, fn: Callable[[], Any], source: str = "core") -> Any:
    """Herhangi bir fonksiyon çağrısını milisaniye bazında ölçer ve kara kutuya kaydeder."""
    t0 = time.perf_counter()
    ok = True
    err = ""
    try:
        return fn()
    except Exception as exc:
        ok = False
        err = str(exc)
        raise
    finally:
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        entry: Dict[str, Any] = {
            "kind": "span",
            "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "name": name,
            "source": source,
            "ms": ms,
            "ok": ok,
        }
        if err:
            entry["error"] = err[:120]
        _record_entry(entry)


def get_recent_traces(limit: int = 8) -> List[Dict[str, Any]]:
    if _RING:
        return list(_RING)[-max(1, limit):]
    if not TRACE_LOG.is_file():
        return []
    try:
        lines = [ln.strip() for ln in TRACE_LOG.read_text(encoding="utf-8").splitlines() if ln.strip()]
        out: List[Dict[str, Any]] = []
        for ln in lines[-max(1, limit):]:
            try:
                out.append(json.loads(ln))
            except Exception:
                continue
        return out
    except Exception:
        return []


def format_flight_report() -> str:
    attach_to_event_bus()
    recent = get_recent_traces(limit=6)
    total = len(_RING)
    if total == 0 and TRACE_LOG.is_file():
        try:
            total = sum(1 for ln in TRACE_LOG.read_text(encoding="utf-8").splitlines() if ln.strip())
        except Exception:
            total = 0

    lines = [
        "Kara Kutu (Flight Recorder) Raporu:",
        f"- Event Bus bağlantısı: {'aktif' if _SUBSCRIBED else 'pasif'} | Bellekte/Logda iz: {total}",
    ]
    if recent:
        lines.append("- Son izler (trace):")
        for r in recent:
            status = "OK" if r.get("ok", True) else "HATA"
            lines.append(
                f"  * [{r.get('ts', '?')}] ({r.get('kind', '?')}) {r.get('name', '?')} "
                f"| {r.get('ms', 0)} ms | {status}"
            )
    else:
        lines.append("- Henüz kaydedilmiş iz yok.")
    return "\n".join(lines)


if __name__ == "__main__":
    attach_to_event_bus()
    trace_call("demo_islem", lambda: sum(range(10000)), source="self_test")
    from event_bus import emit
    emit("flight.self_test", {"durum": "ok"}, source="self_test")
    print(format_flight_report())