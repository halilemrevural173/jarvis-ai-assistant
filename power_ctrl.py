# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık yerel Windows güç ve ekran kontrolü."""

import ctypes
import subprocess
from typing import Tuple


def lock_screen() -> Tuple[bool, str]:
    """Windows oturumunu kilitler (Win + L)."""
    try:
        ctypes.windll.user32.LockWorkStation()
        return True, "Ekran kilitlendi."
    except Exception as exc:
        return False, f"Ekran kilitlenemedi: {exc}"


def sleep_pc() -> Tuple[bool, str]:
    """Bilgisayarı uyku moduna alır."""
    try:
        ctypes.windll.powrprof.SetSuspendState(0, 1, 0)
        return True, "Bilgisayar uyku moduna alınıyor."
    except Exception as exc:
        return False, f"Uyku moduna alınamadı: {exc}"


def empty_recycle_bin() -> Tuple[bool, str]:
    """Geri Dönüşüm Kutusunu sessizce boşaltır."""
    try:
        # SHERB_NOCONFIRMATION (1) | SHERB_NOPROGRESSUI (2) | SHERB_NOSOUND (4) = 7
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7)
        return True, "Geri dönüşüm kutusu boşaltıldı."
    except Exception as exc:
        return False, f"Geri dönüşüm kutusu boşaltılamadı: {exc}"


def open_task_manager() -> Tuple[bool, str]:
    """Görev Yöneticisi'ni açar."""
    try:
        subprocess.Popen(["taskmgr.exe"])
        return True, "Görev Yöneticisi açılıyor."
    except Exception as exc:
        return False, f"Görev Yöneticisi açılamadı: {exc}"


if __name__ == "__main__":
    print("[OK] power_ctrl.py hazir (kilit, uyku, cop kutusu, gorev yoneticisi).")
