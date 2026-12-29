# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Task Scheduler: Hafif yerel saat/aralık zamanlayıcı (sıfır API)."""

import datetime
import json
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SCHED_FILE = DATA_DIR / "schedules.json"

DEFAULT_TASKS: List[Dict[str, Any]] = [
    {"id": "daily_digest_22", "time": "22:00", "command": "günlük özet", "enabled": True, "last_run_date": ""},
]


def load_schedules() -> List[Dict[str, Any]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SCHED_FILE.is_file():
        SCHED_FILE.write_text(json.dumps(DEFAULT_TASKS, ensure_ascii=False, indent=2), encoding="utf-8")
        return list(DEFAULT_TASKS)
    try:
        raw = json.loads(SCHED_FILE.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else list(DEFAULT_TASKS)
    except Exception:
        return list(DEFAULT_TASKS)


def save_schedules(tasks: List[Dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SCHED_FILE.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")


def tick_due_tasks() -> List[str]:
    """Vakti gelen görevleri bir kez çalıştırır."""
    now = datetime.datetime.now()
    today = now.date().isoformat()
    hhmm = now.strftime("%H:%M")
    tasks = load_schedules()
    ran: List[str] = []
    changed = False

    for t in tasks:
        if not t.get("enabled"):
            continue
        if t.get("last_run_date") == today:
            continue
        if hhmm >= str(t.get("time", "23:59")):
            cmd = str(t.get("command", "")).strip()
            if cmd:
                try:
                    from local_router import try_local_intent
                    try_local_intent(cmd)
                except Exception:
                    pass
                t["last_run_date"] = today
                ran.append(f"{t.get('id')} ({cmd})")
                changed = True

    if changed:
        save_schedules(tasks)
    return ran


def format_scheduler_status() -> str:
    tasks = load_schedules()
    lines = [f"Task Scheduler ({len(tasks)} görev):"]
    for t in tasks:
        st = "AKTİF" if t.get("enabled") else "PASİF"
        lines.append(f"  * [{st}] {t.get('time')} -> '{t.get('command')}' (son: {t.get('last_run_date') or '-'})")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_scheduler_status())