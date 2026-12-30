# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Chaos Test: Çoklu thread Event Bus, MemOS & Flight Recorder stres testi."""

import concurrent.futures
import time
from typing import Dict, List


def run_chaos_test(events_per_worker: int = 25, workers: int = 4) -> str:
    t0 = time.perf_counter()
    errors: List[str] = []
    emitted = 0

    try:
        from flight_recorder import attach_to_event_bus
        attach_to_event_bus()
    except Exception as exc:
        errors.append(f"flight_recorder attach: {exc}")

    def _spam_worker(wid: int) -> int:
        from event_bus import emit
        cnt = 0
        for i in range(events_per_worker):
            try:
                emit("chaos.ping", {"worker": wid, "seq": i}, source="chaos_test")
                cnt += 1
            except Exception as exc:
                errors.append(f"worker {wid} seq {i}: {exc}")
        return cnt

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_spam_worker, w) for w in range(workers)]
        for f in futs:
            emitted += f.result()

    # Kritik modül duman testi
    checks: Dict[str, bool] = {}
    for mod, fn in [
        ("hyper_loop", "beat_once"),
        ("cortex_engine", "evaluate_state"),
        ("policy_guard", "format_policy_status"),
        ("mem_os", "format_memos_status"),
        ("workflow_dag", "format_workflow_status"),
        ("mcp_bridge", "format_mcp_status"),
    ]:
        try:
            getattr(__import__(mod), fn)()
            checks[mod] = True
        except Exception as exc:
            checks[mod] = False
            errors.append(f"{mod}.{fn}: {exc}")

    ms = round((time.perf_counter() - t0) * 1000.0, 1)
    ok_mods = sum(1 for v in checks.values() if v)
    return (
        f"Chaos Test Sonucu ({ms} ms):\n"
        f"- Event Bus stres: {emitted}/{events_per_worker * workers} olay hatasız ({workers} thread)\n"
        f"- Kritik modül sağlığı: {ok_mods}/{len(checks)} PASS\n"
        f"- Hata sayısı: {len(errors)}"
        + (("\n- Hatalar: " + "; ".join(errors[:5])) if errors else "")
    )


if __name__ == "__main__":
    print(run_chaos_test())