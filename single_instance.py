# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Single Instance: Aynı anda iki Jarvis çalışmasını önleyen PID kilidi."""

import atexit
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PID_FILE = BASE_DIR / "data" / "jarvis.pid"


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def acquire_lock() -> tuple[bool, str]:
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    if PID_FILE.is_file():
        try:
            old_pid = int(PID_FILE.read_text(encoding="utf-8").strip())
            if old_pid != os.getpid() and _pid_alive(old_pid):
                return False, f"Jarvis zaten çalışıyor (PID {old_pid})."
        except Exception:
            pass
    PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    atexit.register(release_lock)
    return True, f"Tek örnek kilidi alındı (PID {os.getpid()})."


def release_lock() -> None:
    try:
        if PID_FILE.is_file() and PID_FILE.read_text(encoding="utf-8").strip() == str(os.getpid()):
            PID_FILE.unlink()
    except Exception:
        pass


if __name__ == "__main__":
    print(acquire_lock()[1])
    release_lock()