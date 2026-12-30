# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Delta Sync: Drive yedekleme için sadece değişen dosyaları paketler (sıfır API)."""

import datetime
import hashlib
import json
import zipfile
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MANIFEST = DATA_DIR / "delta_manifest.json"
DIST_DIR = BASE_DIR / "dist"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def _current_hashes() -> Dict[str, str]:
    out: Dict[str, str] = {}
    for p in sorted(BASE_DIR.glob("*.py")):
        if p.name.startswith("_patch_") or p.name.startswith("_test_"):
            continue
        out[p.name] = _sha256(p)
    return out


def build_delta_zip(update_manifest: bool = True) -> str:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    prev: Dict[str, str] = {}
    if MANIFEST.is_file():
        try:
            prev = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except Exception:
            prev = {}

    cur = _current_hashes()
    changed: List[str] = [k for k, v in cur.items() if prev.get(k) != v]

    if not changed:
        return "Delta Sync: Son kayıttan bu yana değişen veya yeni .py dosyası yok."

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    zpath = DIST_DIR / f"delta_patch_{stamp}.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in changed:
            p = BASE_DIR / fname
            if p.is_file():
                zf.write(p, arcname=fname)

    if update_manifest:
        MANIFEST.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")

    kb = round(zpath.stat().st_size / 1024.0, 1)
    sample = ", ".join(changed[:6]) + ("..." if len(changed) > 6 else "")
    return (
        f"Delta Sync Paketi Hazır:\n"
        f"- Dosya: {zpath.name} ({kb} KB)\n"
        f"- Değişen/Yeni dosya sayısı: {len(changed)} ({sample})"
    )


def format_delta_status() -> str:
    cur = _current_hashes()
    if not MANIFEST.is_file():
        return f"Delta Sync Durumu: Henüz baz manifest yok ({len(cur)} kök .py hazır). 'delta al' ile oluşturabilirsin."
    try:
        prev = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except Exception:
        prev = {}
    changed = [k for k, v in cur.items() if prev.get(k) != v]
    return f"Delta Sync Durumu: Son manifeste göre {len(changed)} dosya değişmiş/yeni."


if __name__ == "__main__":
    print(format_delta_status())