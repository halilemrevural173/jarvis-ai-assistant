# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Yerel Sistem & Donanım İzleme (CPU, RAM, Disk, Pil)."""

import ctypes
import shutil
from typing import Dict


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class _SystemPowerStatus(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_byte),
        ("BatteryFlag", ctypes.c_byte),
        ("BatteryLifePercent", ctypes.c_byte),
        ("SystemStatusFlag", ctypes.c_byte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


def get_system_stats() -> Dict[str, str]:
    """CPU, RAM, disk ve pil bilgisini döndürür (psutil varsa onu kullanır)."""
    stats: Dict[str, str] = {}

    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0.2)
        vm = psutil.virtual_memory()
        stats["cpu"] = f"%{cpu:.0f}"
        stats["ram"] = f"%{vm.percent:.0f} ({vm.used / (1024**3):.1f} / {vm.total / (1024**3):.1f} GB)"
        bat = psutil.sensors_battery()
        if bat:
            plug = "şarjda" if bat.power_plugged else "pilde"
            stats["battery"] = f"%{bat.percent:.0f} ({plug})"
    except Exception:
        # ctypes fallback (Windows)
        mem = _MemoryStatusEx()
        mem.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            total_gb = mem.ullTotalPhys / (1024**3)
            used_gb = (mem.ullTotalPhys - mem.ullAvailPhys) / (1024**3)
            stats["ram"] = f"%{mem.dwMemoryLoad} ({used_gb:.1f} / {total_gb:.1f} GB)"
        pwr = _SystemPowerStatus()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(pwr)):
            if 0 <= pwr.BatteryLifePercent <= 100:
                plug = "şarjda" if pwr.ACLineStatus == 1 else "pilde"
                stats["battery"] = f"%{pwr.BatteryLifePercent} ({plug})"

    try:
        total, used, free = shutil.disk_usage("C:\\")
        stats["disk"] = f"%{used * 100 / total:.0f} dolu ({free / (1024**3):.1f} GB boş)"
    except Exception:
        pass

    return stats


def format_system_report() -> str:
    s = get_system_stats()
    if not s:
        return "Sistem bilgileri okunamadı."
    lines = ["Sistem Durumu:"]
    if "cpu" in s:
        lines.append(f"- CPU: {s['cpu']}")
    if "ram" in s:
        lines.append(f"- RAM: {s['ram']}")
    if "disk" in s:
        lines.append(f"- Disk (C:): {s['disk']}")
    if "battery" in s:
        lines.append(f"- Pil: {s['battery']}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_system_report())
