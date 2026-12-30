# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Resource Guard: Süreç belleği ve sistem kaynağı bekçisi (sıfır API)."""

import ctypes
import ctypes.wintypes as wt
import os
import sys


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
    if os.name == "nt":
        try:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.GetCurrentProcess.argtypes = []
            k32.GetCurrentProcess.restype = wt.HANDLE

            fn = getattr(k32, "K32GetProcessMemoryInfo", None)
            if fn is None:
                psapi = ctypes.WinDLL("psapi", use_last_error=True)
                fn = psapi.GetProcessMemoryInfo
            fn.argtypes = [wt.HANDLE, ctypes.POINTER(_PROCESS_MEMORY_COUNTERS), wt.DWORD]
            fn.restype = wt.BOOL

            pmc = _PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(pmc)
            handle = k32.GetCurrentProcess()
            if fn(handle, ctypes.byref(pmc), pmc.cb):
                return round(pmc.WorkingSetSize / (1024 * 1024), 1)
        except Exception:
            return -1.0
        return -1.0

    try:
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        mb = rss / (1024 * 1024) if sys.platform == "darwin" else rss / 1024
        return round(mb, 1)
    except Exception:
        return -1.0


def format_resource_report(limit_mb: float = 512.0) -> str:
    limit = max(16.0, float(limit_mb))
    ram = get_process_ram_mb()
    pid = os.getpid()
    if ram < 0:
        return f"Resource Guard (PID {pid}): RAM ölçümü alınamadı."
    status = "NORMAL" if ram < limit else "YÜKSEK"
    return f"Resource Guard (PID {pid}): {ram} MB / {limit} MB limit [{status}]"


if __name__ == "__main__":
    print(format_resource_report())