# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır API arka plan görev zamanlayıcısı ve proaktif eşik nöbetçisi."""

import ctypes
import datetime
import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
JOBS_FILE = DATA_DIR / "cron_jobs.json"

_RUNNING = False
_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_THREAD: Optional[threading.Thread] = None
_LAST_FIRED: Dict[str, str] = {}
_LAST_BATTERY_ALERT = 0.0


def _notify(title: str, message: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x00040040)
    except Exception:
        pass


def load_jobs() -> List[Dict[str, str]]:
    if not JOBS_FILE.is_file():
        return [
            {"id": "sabah_ozet", "time": "08:30", "command": "tam durum", "enabled": "true"},
        ]
    try:
        data = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_jobs(jobs: List[Dict[str, str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_FILE.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")


def add_daily_job(hhmm: str, command: str) -> Tuple[bool, str]:
    hhmm = (hhmm or "").strip()
    if not re.match(r"^\d{2}:\d{2}$", hhmm):
        return False, "Saat formatı SS:DD olmalı (örnek: 08:30)."
    cmd = (command or "").strip()
    if not cmd:
        return False, "Çalıştırılacak komut boş olamaz."
    jobs = load_jobs()
    jid = f"job_{int(time.time())}"
    jobs.append({"id": jid, "time": hhmm, "command": cmd, "enabled": "true"})
    save_jobs(jobs)
    return True, f"Günlük görev eklendi: her gün {hhmm} -> '{cmd}'"


def _check_battery_guard() -> None:
    global _LAST_BATTERY_ALERT
    now = time.time()
    if now - _LAST_BATTERY_ALERT < 900:  # 15 dk cooldown
        return
    try:
        from sys_monitor import get_system_stats
        s = get_system_stats()
        bat = str(s.get("battery", ""))
        m = re.search(r"(\d+)\s*%", bat)
        if m and int(m.group(1)) <= 20 and "şarj" not in bat.lower() and "priz" not in bat.lower():
            _LAST_BATTERY_ALERT = now
            _notify("Jarvis Pil Uyarısı", f"Pil seviyesi kritik: {bat}. Şarja takmanı öneririm.")
    except Exception:
        pass


def _loop(poll_sec: float = 20.0) -> None:
    while not _STOP_EVENT.is_set():
        now = datetime.datetime.now()
        today = now.strftime("%Y-%m-%d")
        hhmm = now.strftime("%H:%M")

        for job in load_jobs():
            if str(job.get("enabled", "true")).lower() != "true":
                continue
            if job.get("time") == hhmm:
                key = f"{job.get('id', hhmm)}_{today}"
                if _LAST_FIRED.get(key) != "done":
                    _LAST_FIRED[key] = "done"
                    cmd = job.get("command", "")
                    try:
                        from intent_bus import dispatch_intent as try_local_intent
                        res = try_local_intent(cmd)
                        if res:
                            print(f"[CRON {hhmm}] '{cmd}' -> {res}")
                    except Exception as exc:
                        print(f"[CRON HATA] {cmd}: {exc}")

        _check_battery_guard()
        _STOP_EVENT.wait(poll_sec)


def set_scheduler_mode(enabled: bool) -> Tuple[bool, str]:
    global _RUNNING, _THREAD
    with _LOCK:
        _RUNNING = bool(enabled)
    if enabled:
        _STOP_EVENT.clear()
        if _THREAD is None or not _THREAD.is_alive():
            _THREAD = threading.Thread(target=_loop, daemon=True)
            _THREAD.start()
        return True, "Arka plan zamanlayıcısı ve pil nöbetçisi başlatıldı."
    _STOP_EVENT.set()
    return True, "Arka plan zamanlayıcısı durduruldu."


def is_scheduler_running() -> bool:
    with _LOCK:
        return _RUNNING


def format_scheduler_status() -> str:
    jobs = load_jobs()
    state = "çalışıyor" if is_scheduler_running() else "kapalı"
    lines = [f"Zamanlayıcı Durumu: {state} ({len(jobs)} görev)"]
    for j in jobs:
        lines.append(f"- {j.get('time', '??:??')} -> {j.get('command', '')}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_scheduler_status())
