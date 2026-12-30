# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Perf Profiler: Yerel komut ve modül yanıt süresi (ms) ölçer (sıfır API)."""

import json
import time
from pathlib import Path
from typing import Callable, Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PERF_FILE = DATA_DIR / "perf_log.json"


def _load() -> List[Dict[str, object]]:
    if not PERF_FILE.is_file():
        return []
    try:
        raw = json.loads(PERF_FILE.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else []
    except Exception:
        return []


def record_ms(label: str, ms: float) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    items = _load()
    items.insert(0, {"label": label, "ms": round(ms, 2)})
    PERF_FILE.write_text(json.dumps(items[:100], ensure_ascii=False, indent=2), encoding="utf-8")


def benchmark_probes() -> str:
    probes: List[tuple[str, Callable[[], object]]] = [
        ("resource_guard", lambda: __import__("resource_guard").get_process_ram_mb()),
        ("net_watchdog", lambda: __import__("net_watchdog").check_network()),
        ("config_manager", lambda: __import__("config_manager").load_config()),
    ]
    lines = ["Perf Profiler (Hızlı Ölçüm):"]
    for name, fn in probes:
        t0 = time.perf_counter()
        try:
            fn()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            record_ms(name, ms)
            lines.append(f"  * {name}: {ms} ms")
        except Exception as exc:
            lines.append(f"  * {name}: HATA ({exc})")
    return "\n".join(lines)


if __name__ == "__main__":
    print(benchmark_probes())