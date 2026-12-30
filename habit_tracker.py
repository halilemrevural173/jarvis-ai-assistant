# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Habit Tracker: Günlük alışkanlık ve seri (streak) sayacı (sıfır API)."""

import datetime
import json
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
HABIT_FILE = DATA_DIR / "habits.json"

DEFAULT_HABITS: Dict[str, List[str]] = {
    "yks_odak": [],
    "kod_gelistirme": [],
    "yuruyus_spor": [],
}


def _load() -> Dict[str, List[str]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not HABIT_FILE.is_file():
        HABIT_FILE.write_text(json.dumps(DEFAULT_HABITS, ensure_ascii=False, indent=2), encoding="utf-8")
        return {k: list(v) for k, v in DEFAULT_HABITS.items()}
    try:
        raw = json.loads(HABIT_FILE.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {k: list(v) for k, v in DEFAULT_HABITS.items()}
    except Exception:
        return {k: list(v) for k, v in DEFAULT_HABITS.items()}


def _save(data: Dict[str, List[str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HABIT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def mark_done(habit: str) -> str:
    key = (habit or "").strip().lower().replace(" ", "_") or "yks_odak"
    today = datetime.date.today().isoformat()
    data = _load()
    days = data.setdefault(key, [])
    if today not in days:
        days.append(today)
        days.sort()
        _save(data)
    return f"Habit Tracker: '{key}' bugün ({today}) tamamlandı. Toplam gün: {len(days)}"


def _streak(days: List[str]) -> int:
    if not days:
        return 0
    s = set(days)
    cur = datetime.date.today()
    if cur.isoformat() not in s:
        cur = cur - datetime.timedelta(days=1)
    cnt = 0
    while cur.isoformat() in s:
        cnt += 1
        cur = cur - datetime.timedelta(days=1)
    return cnt


def format_habits_status() -> str:
    data = _load()
    lines = ["Habit Tracker (Seri & Toplam):"]
    for k, days in data.items():
        lines.append(f"  * {k}: seri={_streak(days)} gün | toplam={len(days)}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_habits_status())