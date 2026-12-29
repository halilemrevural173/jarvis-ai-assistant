# -*- coding: utf-8 -*-
"""Yapılandırılmış JSONL Gözlemlenebilirlik ve Araç Performans Ölçümü."""

import json
import pathlib
import threading
import time
from collections import deque
from datetime import datetime
from typing import Any, Callable, Dict, Tuple

METRICS_PATH = pathlib.Path(__file__).resolve().parent / "logs" / "metrics.jsonl"
_lock = threading.Lock()


def log_metric(event: str, duration_ms: float, ok: bool, error: str = "", extra: Dict[str, Any] | None = None) -> None:
    record: Dict[str, Any] = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "event": event,
        "duration_ms": round(duration_ms, 2),
        "ok": bool(ok),
    }
    if error:
        record["error"] = error[:240]
    if extra:
        record.update(extra)

    with _lock:
        METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with METRICS_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def measure_call(event: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Tuple[bool, Any, float]:
    t0 = time.perf_counter()
    try:
        res = fn(*args, **kwargs)
        ms = (time.perf_counter() - t0) * 1000.0
        log_metric(event, ms, True)
        return True, res, ms
    except Exception as e:
        ms = (time.perf_counter() - t0) * 1000.0
        log_metric(event, ms, False, error=f"{type(e).__name__}: {e}")
        return False, e, ms


def get_metrics_summary(limit: int = 200) -> str:
    """Son JSONL metrik kayitlarindan kisa performans ozeti uretir."""
    if not METRICS_PATH.exists():
        return "Metrik: Henüz kayıt yok (logs/metrics.jsonl)"
    try:
        with METRICS_PATH.open("r", encoding="utf-8", errors="replace") as f:
            lines = list(deque(f, maxlen=max(1, limit)))
    except Exception as exc:
        return f"Metrik okuma hatası: {exc}"
    if not lines:
        return "Metrik: Kayıt boş."

    total = ok_cnt = err_cnt = 0
    total_ms = 0.0
    local_cnt = cloud_cnt = 0
    by_event = {}

    for ln in lines:
        try:
            rec = json.loads(ln)
        except Exception:
            continue
        total += 1
        ms = float(rec.get("duration_ms") or 0.0)
        total_ms += ms
        if rec.get("ok"):
            ok_cnt += 1
        else:
            err_cnt += 1
        ev = str(rec.get("event") or "bilinmeyen")
        by_event.setdefault(ev, []).append(ms)
        route = str(rec.get("route") or rec.get("model") or "").lower()
        if "ollama" in route or "local" in route:
            local_cnt += 1
        elif route:
            cloud_cnt += 1

    if total == 0:
        return "Metrik: Geçerli kayıt yok."

    avg_ms = total_ms / total
    slowest_ev, slowest_ms = max(
        ((k, sum(v) / len(v)) for k, v in by_event.items()),
        key=lambda x: x[1],
    )
    route_txt = f" | Ollama: {local_cnt} / Cloud: {cloud_cnt}" if (local_cnt or cloud_cnt) else ""
    return (
        f"Metrik (son {total}): {ok_cnt} OK / {err_cnt} Hata | "
        f"Ort: {avg_ms:.0f} ms | En yavaş: {slowest_ev} ({slowest_ms:.0f} ms){route_txt}"
    )
