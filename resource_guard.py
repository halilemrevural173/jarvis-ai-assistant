# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Resource Guard: Süreç belleği ve sistem kaynağı bekçisi (sıfır API)."""

import ctypes
import ctypes.wintypes as wt
import os


class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wt.DWORD),
        ("PageFaultCount", wt.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def get_process_ram_mb() -> float:
    try:
        pmc = _PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb)
        if ok:
            return round(pmc.WorkingSetSize / (1024 * 1024), 1)
    except Exception:
        pass
    return -1.0


def format_resource_report(limit_mb: float = 512.0) -> str:
    ram = get_process_ram_mb()
    pid = os.getpid()
    if ram < 0:
        return f"Resource Guard (PID {pid}): RAM ölçümü alınamadı."
    status = "NORMAL" if ram < limit_mb else "YÜKSEK"
    return f"Resource Guard (PID {pid}): {ram} MB / {limit_mb} MB limit [{status}]"


if __name__ == "__main__":
    print(format_resource_report())