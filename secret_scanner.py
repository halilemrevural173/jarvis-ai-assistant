# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Secret Scanner: GitHub öncesi sızıntı/token tarayıcı (sıfır API)."""

import re
from pathlib import Path
from typing import List, Tuple

BASE_DIR = Path(__file__).resolve().parent
PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("OpenAI/API Key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("GitHub PAT", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("AWS Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key", re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]


def scan_secrets(limit: int = 20) -> str:
    hits: List[str] = []
    for p in sorted(BASE_DIR.glob("*.py")):
        if p.name.startswith("_patch_") or p.name.startswith("_test_"):
            continue
        try:
            lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, start=1):
            for label, rx in PATTERNS:
                if rx.search(line):
                    hits.append(f"{p.name}:{idx} [{label}]")
                    if len(hits) >= limit:
                        break
            if len(hits) >= limit:
                break
        if len(hits) >= limit:
            break

    if not hits:
        return "Secret Scanner: Kök .py dosyalarında kritik token/anahtar sızıntısı bulunmadı."
    return "Secret Scanner Uyarıları:\n- " + "\n- ".join(hits)


if __name__ == "__main__":
    print(scan_secrets())