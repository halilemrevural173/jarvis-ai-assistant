# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Backup Verifier: dist/ altındaki son .zip yedeğini doğrular (sıfır API)."""

import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
CRITICAL = ("local_router.py", "hyper_loop.py", "cockpit_hud.py", "mem_os.py")


def verify_latest_backup() -> str:
    if not DIST_DIR.is_dir():
        return "Backup Verifier: dist/ klasörü henüz yok."
    zips = sorted(DIST_DIR.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not zips:
        return "Backup Verifier: dist/ içinde doğrulanacak .zip paketi yok."

    latest = zips[0]
    try:
        with zipfile.ZipFile(latest, "r") as zf:
            bad = zf.testzip()
            names = set(Path(n).name for n in zf.namelist())
            total = len(zf.namelist())
    except Exception as exc:
        return f"Backup Verifier HATA ({latest.name}): {exc}"

    if bad is not None:
        return f"Backup Verifier BAŞARISIZ ({latest.name}): Bozuk dosya -> {bad}"

    missing = [m for m in CRITICAL if m not in names]
    if latest.name.startswith("delta_patch_"):
        return f"Backup Verifier OK ({latest.name}): CRC temiz, {total} fark dosyası."
    if missing:
        return f"Backup Verifier UYARI ({latest.name}): CRC temiz ({total} dosya), eksik kritik: {', '.join(missing)}"
    return f"Backup Verifier OK ({latest.name}): CRC temiz, {total} dosya ve tüm kritik modüller mevcut."


if __name__ == "__main__":
    print(verify_latest_backup())