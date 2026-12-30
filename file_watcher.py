# -*- coding: utf-8 -*-
"""Robot Core v35.10 — File Watcher: Klasör değişiklik tarayıcı & Event Bus tetikleyici (sıfır API)."""

import json
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SNAP_FILE = DATA_DIR / "watch_snapshot.json"


def _scan_dir(target: Path) -> Dict[str, float]:
    out: Dict[str, float] = {}
    if not target.is_dir():
        return out
    for p in sorted(target.glob("*.py")):
        if p.name.startswith("_"):
            continue
        try:
            out[p.name] = p.stat().st_mtime
        except Exception:
            continue
    return out


def check_changes(folder: str = "plugins") -> str:
    target = BASE_DIR / (folder or "plugins")
    current = _scan_dir(target)
    prev: Dict[str, float] = {}
    if SNAP_FILE.is_file():
        try:
            prev = json.loads(SNAP_FILE.read_text(encoding="utf-8"))
        except Exception:
            prev = {}

    added: List[str] = [k for k in current if k not in prev]
    modified: List[str] = [k for k, m in current.items() if k in prev and prev[k] != m]
    removed: List[str] = [k for k in prev if k not in current]

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SNAP_FILE.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")

    if added or modified or removed:
        try:
            from event_bus import emit
            emit("watcher.changed", payload={"folder": folder, "added": added, "modified": modified, "removed": removed}, source="file_watcher")
        except Exception:
            pass
        return (
            f"File Watcher ({folder}/): +{len(added)} yeni, ~{len(modified)} değişti, -{len(removed)} silindi."
        )
    return f"File Watcher ({folder}/): Değişiklik yok ({len(current)} dosya izleniyor)."


if __name__ == "__main__":
    print(check_changes("plugins"))