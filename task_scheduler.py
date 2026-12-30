# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Task Scheduler: Hafif yerel saat/aralık zamanlayıcı (sıfır API)."""

import copy
import datetime
import json
import os
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SCHED_FILE = DATA_DIR / "schedules.json"
MAX_DAILY_RETRIES = 3

DEFAULT_TASKS: List[Dict[str, Any]] = [
    {"id": "daily_digest_22", "time": "22:00", "command": "günlük özet", "enabled": True, "last_run_date": ""},
]


def load_schedules() -> List[Dict[str, Any]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SCHED_FILE.is_file():
        tasks = copy.deepcopy(DEFAULT_TASKS)
        save_schedules(tasks)
        return tasks
    try:
        raw = json.loads(SCHED_FILE.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [copy.deepcopy(x) for x in raw if isinstance(x, dict)]
        return copy.deepcopy(DEFAULT_TASKS)
    except Exception:
        return copy.deepcopy(DEFAULT_TASKS)


def save_schedules(tasks: List[Dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SCHED_FILE.with_suffix(SCHED_FILE.suffix + ".tmp")
    tmp.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(tmp), str(SCHED_FILE))


def tick_due_tasks() -> List[str]:
    """Vakti gelen görevleri çalıştırır; hata durumunu izler ve atomik kaydeder."""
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
        if hhmm < str(t.get("time", "23:59")):
            continue

        if t.get("today_fail_date") != today:
            t["today_fail_date"] = today
            t["today_fail_count"] = 0

        cmd = str(t.get("command", "")).strip()
        tid = str(t.get("id", "task"))
        if not cmd:
            t["last_run_date"] = today
            t["last_status"] = "skipped_empty"
            t["last_error"] = ""
            ran.append(f"{tid} [boş komut atlandı]")
            changed = True
            continue

        try:
            from intent_bus import dispatch_intent as try_local_intent
            res = try_local_intent(cmd)
            t["last_run_date"] = today
            t["today_fail_count"] = 0
            t["last_error"] = ""
            if res is None:
                t["last_status"] = "no_handler"
                ran.append(f"{tid} ({cmd}) [eşleşme yok]")
            else:
                t["last_status"] = "ok"
                ran.append(f"{tid} ({cmd})")
            changed = True
        except Exception as exc:
            fails = int(t.get("today_fail_count", 0)) + 1
            t["today_fail_count"] = fails
            t["last_status"] = "error"
            t["last_error"] = str(exc)[:160]
            if fails >= MAX_DAILY_RETRIES:
                t["last_run_date"] = today
            ran.append(f"{tid} ({cmd}) [HATA {fails}/{MAX_DAILY_RETRIES}: {exc}]")
            changed = True

    if changed:
        save_schedules(tasks)
    return ran


def format_scheduler_status() -> str:
    tasks = load_schedules()
    lines = [f"Task Scheduler ({len(tasks)} görev):"]
    for t in tasks:
        st = "AKTİF" if t.get("enabled") else "PASİF"
        last_st = t.get("last_status", "")
        extra = f" | durum={last_st}" if last_st else ""
        if t.get("last_error"):
            extra += f" ({str(t['last_error'])[:60]})"
        lines.append(f" * [{st}] {t.get('time')} -> '{t.get('command')}' (son: {t.get('last_run_date') or '-'}{extra})")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_scheduler_status())