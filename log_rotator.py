# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Log Rotator: Büyük log/jsonl dosyalarını otomatik .bak olarak döndürür."""

from pathlib import Path
from typing import List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
TARGETS = ["flight_traces.jsonl", "audit.log", "jarvis.log"]


def rotate_logs(max_bytes: int = MAX_BYTES) -> str:
    rotated: List[str] = []
    for name in TARGETS:
        p = DATA_DIR / name
        if not p.is_file():
            continue
        if p.stat().st_size >= max_bytes:
            bak = p.with_suffix(p.suffix + ".bak")
            if bak.is_file():
                bak.unlink()
            p.rename(bak)
            rotated.append(name)
    if not rotated:
        return "Log Rotator: 5 MB sınırını aşan log dosyası yok."
    return "Log Rotator döndürdü: " + ", ".join(rotated)


if __name__ == "__main__":
    print(rotate_logs())