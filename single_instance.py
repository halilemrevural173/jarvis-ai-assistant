# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Single Instance: Aynı anda iki Jarvis çalışmasını önleyen PID kilidi."""

import atexit
import ctypes
import os
from pathlib import Path
from typing import Tuple

BASE_DIR = Path(__file__).resolve().parent
PID_FILE = BASE_DIR / "data" / "jarvis.pid"
_ATEXIT_REGISTERED = False


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        from ctypes import wintypes as wt

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        ERROR_ACCESS_DENIED = 5
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        k32.OpenProcess.restype = wt.HANDLE
        k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
        k32.GetExitCodeProcess.restype = wt.BOOL
        k32.CloseHandle.argtypes = [wt.HANDLE]
        k32.CloseHandle.restype = wt.BOOL

        handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return ctypes.get_last_error() == ERROR_ACCESS_DENIED
        try:
            code = wt.DWORD(0)
            ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
            return bool(ok and code.value == STILL_ACTIVE)
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def acquire_lock() -> Tuple[bool, str]:
    global _ATEXIT_REGISTERED
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    my_pid = os.getpid()

    for _ in range(3):
        try:
            fd = os.open(str(PID_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, str(my_pid).encode("utf-8"))
            finally:
                os.close(fd)
            if not _ATEXIT_REGISTERED:
                atexit.register(release_lock)
                _ATEXIT_REGISTERED = True
            return True, f"Tek örnek kilidi alındı (PID {my_pid})."
        except FileExistsError:
            try:
                raw = PID_FILE.read_text(encoding="utf-8").strip()
                old_pid = int(raw) if raw else -1
            except FileNotFoundError:
                continue
            except Exception:
                old_pid = -1

            if old_pid == my_pid:
                if not _ATEXIT_REGISTERED:
                    atexit.register(release_lock)
                    _ATEXIT_REGISTERED = True
                return True, f"Tek örnek kilidi zaten bu süreçte (PID {my_pid})."
            if old_pid > 0 and _pid_alive(old_pid):
                return False, f"Jarvis zaten çalışıyor (PID {old_pid})."
            try:
                PID_FILE.unlink()
            except FileNotFoundError:
                continue
            except OSError as exc:
                return False, f"Eski PID kilidi temizlenemedi: {exc}"

    return False, "Tek örnek kilidi alınamadı (yarış durumu)."


def release_lock() -> None:
    try:
        if PID_FILE.is_file() and PID_FILE.read_text(encoding="utf-8").strip() == str(os.getpid()):
            PID_FILE.unlink()
    except Exception:
        pass


if __name__ == "__main__":
    ok, msg = acquire_lock()
    print(msg)
    if ok:
        release_lock()