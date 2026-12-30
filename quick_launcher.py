# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık hızlı klasör, uygulama ve web başlatıcı."""

import os
import subprocess
import webbrowser
from pathlib import Path
from typing import Dict, Tuple

USER_HOME = Path(os.environ.get("USERPROFILE", str(Path.home())))

QUICK_FOLDERS: Dict[str, Path] = {
    "indirilenler": USER_HOME / "Downloads",
    "downloads": USER_HOME / "Downloads",
    "masaüstü": USER_HOME / "OneDrive" / "Desktop" if (USER_HOME / "OneDrive" / "Desktop").is_dir() else USER_HOME / "Desktop",
    "masaustu": USER_HOME / "OneDrive" / "Desktop" if (USER_HOME / "OneDrive" / "Desktop").is_dir() else USER_HOME / "Desktop",
    "belgeler": USER_HOME / "Documents",
    "jarvis": Path(__file__).resolve().parent,
    "proje": Path(__file__).resolve().parent,
}

QUICK_APPS: Dict[str, str] = {
    "not defteri": "notepad.exe",
    "notepad": "notepad.exe",
    "hesap makinesi": "calc.exe",
    "calculator": "calc.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "ayarlar": "ms-settings:",
    "settings": "ms-settings:",
    "dosya gezgini": "explorer.exe",
    "explorer": "explorer.exe",
}

QUICK_URLS: Dict[str, str] = {
    "github": "https://github.com",
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "takvim": "https://calendar.google.com",
    "google takvim": "https://calendar.google.com",
    "drive": "https://drive.google.com",
    "google drive": "https://drive.google.com",
    "spotify": "https://open.spotify.com",
}


def quick_open(target: str) -> Tuple[bool, str]:
    """Verilen hedefi (klasör, uygulama veya web sitesi) açar."""
    key = (target or "").strip().lower()
    if key in QUICK_FOLDERS:
        folder = QUICK_FOLDERS[key]
        if folder.is_dir():
            os.startfile(str(folder))
            return True, f"'{key}' klasörü açıldı."
        return False, f"Klasör bulunamadı: {folder}"

    if key in QUICK_APPS:
        cmd = QUICK_APPS[key]
        try:
            if cmd.endswith(":"):
                os.startfile(cmd)
            else:
                subprocess.Popen([cmd])
            return True, f"'{key}' açılıyor."
        except Exception as exc:
            return False, f"'{key}' açılamadı: {exc}"

    if key in QUICK_URLS:
        webbrowser.open(QUICK_URLS[key])
        return True, f"'{key}' tarayıcıda açılıyor."

    return False, f"Tanımlı kısayol bulunamadı: {target}"


if __name__ == "__main__":
    print(f"[OK] quick_launcher.py hazir ({len(QUICK_FOLDERS)} klasor, {len(QUICK_APPS)} uygulama, {len(QUICK_URLS)} site).")
