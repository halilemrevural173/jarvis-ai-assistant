# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Health Check: Tek komutluk 0-100 sistem sağlık skoru (sıfır API)."""

import shutil
import socket
from pathlib import Path
from typing import List, Tuple

BASE_DIR = Path(__file__).resolve().parent


def _port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def run_health_check() -> str:
    score = 100
    notes: List[Tuple[str, str]] = []

    # 1) self_coder
    try:
        out = __import__("self_coder").scan_all_python()
        if "0 sözdizimi hatası, 0 BOM uyarısı" in out:
            notes.append(("OK", "Sözdizimi & BOM: temiz"))
        else:
            score -= 25
            notes.append(("WARN", "Sözdizimi/BOM uyarısı var"))
    except Exception as exc:
        score -= 15
        notes.append(("ERR", f"self_coder: {exc}"))

    # 2) silent_error_hunter
    try:
        hits = __import__("silent_error_hunter").scan_silent_errors(limit=10)
        if not hits:
            notes.append(("OK", "Sessiz hata (except:pass): yok"))
        else:
            score -= min(10, len(hits))
            notes.append(("WARN", f"Sessiz hata: {len(hits)} bulgu"))
    except Exception:
        notes.append(("SKIP", "silent_error_hunter okunamadı"))

    # 3) fact_checker
    try:
        fc = __import__("fact_checker").check_memory_conflicts()
        if "belirgin çelişki bulunmadı" in fc:
            notes.append(("OK", "MemOS çelişki kontrolü: temiz"))
        else:
            score -= 10
            notes.append(("WARN", "MemOS içinde olası çelişki var"))
    except Exception:
        notes.append(("SKIP", "fact_checker okunamadı"))

    # 4) Disk alanı
    try:
        usage = shutil.disk_usage(str(BASE_DIR))
        free_gb = round(usage.free / (1024 ** 3), 1)
        if free_gb < 2.0:
            score -= 15
            notes.append(("WARN", f"Düşük disk alanı: {free_gb} GB boş"))
        else:
            notes.append(("OK", f"Disk alanı: {free_gb} GB boş"))
    except Exception:
        pass

    # 5) Kokpit HUD portu
    hud_up = _port_open("127.0.0.1", 8770)
    notes.append(("INFO", f"Kokpit HUD (8770): {'AKTİF' if hud_up else 'PASİF'}"))

    score = max(0, min(100, score))
    lines = [f"Jarvis Sağlık Skoru: {score}/100"]
    for tag, msg in notes:
        lines.append(f"  [{tag}] {msg}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(run_health_check())