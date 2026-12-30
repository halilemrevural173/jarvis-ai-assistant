# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık yerel Windows ekran görüntüsü aracı."""

import datetime
import os
import subprocess
from pathlib import Path
from typing import Tuple

SS_DIR = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Pictures" / "Jarvis_SS"


def take_screenshot() -> Tuple[bool, str]:
    """Tam ekran görüntüsünü PNG olarak Resimler/Jarvis_SS klasörüne kaydeder."""
    try:
        SS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        out_path = SS_DIR / f"ekran_{stamp}.png"

        ps_cmd = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
            "$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
            "$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height; "
            "$g = [System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); "
            f"$bmp.Save('{str(out_path)}', [System.Drawing.Imaging.ImageFormat]::Png); "
            "$g.Dispose(); $bmp.Dispose()"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        if out_path.is_file():
            return True, f"Ekran görüntüsü kaydedildi: {out_path}"
        return False, "Ekran görüntüsü dosyası oluşturulamadı."
    except Exception as exc:
        return False, f"Ekran görüntüsü alınamadı: {exc}"


def open_screenshots_folder() -> Tuple[bool, str]:
    """Ekran görüntülerinin kaydedildiği klasörü açar."""
    try:
        SS_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(SS_DIR))
        return True, f"Ekran görüntüleri klasörü açıldı: {SS_DIR}"
    except Exception as exc:
        return False, f"Klasör açılamadı: {exc}"


if __name__ == "__main__":
    print(f"[OK] screen_tools.py hazir (kayit klasoru: {SS_DIR}).")
