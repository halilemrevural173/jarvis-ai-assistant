# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Release Builder: Temiz paketleme & sözdizimi/BOM kapısı (sıfır API)."""

import datetime
import py_compile
import zipfile
from pathlib import Path
from typing import List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
SKIP_DIRS = {"__pycache__", "yedekler", "dist", ".git", ".venv", "venv"}
SKIP_EXT = {".pyc", ".pyo", ".log", ".tmp"}


def _check_all_root_py() -> Tuple[int, List[str]]:
    errors: List[str] = []
    count = 0
    for p in sorted(BASE_DIR.glob("*.py")):
        if p.name.startswith("_patch_") or p.name.startswith("_test_"):
            continue
        count += 1
        raw = p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"BOM uyarısı: {p.name}")
        try:
            py_compile.compile(str(p), doraise=True)
        except Exception as exc:
            errors.append(f"Syntax hatası ({p.name}): {exc}")
    return count, errors


def build_release(create_zip: bool = True) -> str:
    py_count, errors = _check_all_root_py()
    if errors:
        return "Paketleme iptal edildi (hatalar var):\n- " + "\n- ".join(errors[:15])

    if not create_zip:
        return f"Release kontrolü PASS: {py_count} kök modül temiz, paketlemeye hazır."

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = DIST_DIR / f"jarvis_release_{stamp}.zip"

    added = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in BASE_DIR.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(BASE_DIR)
            if any(part in SKIP_DIRS for part in rel.parts):
                continue
            if p.suffix.lower() in SKIP_EXT or p.name.startswith("_patch_") or p.name.startswith("_test_"):
                continue
            zf.write(p, arcname=str(rel))
            added += 1

    size_kb = round(zip_path.stat().st_size / 1024.0, 1)
    return (
        f"Release Paketi Hazır:\n"
        f"- Dosya: {zip_path.name} ({size_kb} KB)\n"
        f"- Eklenen temiz dosya: {added} | Kontrol edilen kök .py: {py_count}\n"
        f"- Sonuç: 0 sözdizimi hatası, 0 BOM uyarısı."
    )


if __name__ == "__main__":
    print(build_release(create_zip=False))