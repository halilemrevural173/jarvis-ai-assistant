# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Command Alias: Tek kelimelik makro zincirleri (data/aliases.json, sıfır API)."""

import json
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ALIAS_FILE = DATA_DIR / "aliases.json"

DEFAULT_ALIASES: Dict[str, List[str]] = {
    "yks": ["odak modu başlat", "kalp atışı başlat"],
    "kontrol": ["sağlık skoru", "delta durumu"],
}


def load_aliases() -> Dict[str, List[str]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not ALIAS_FILE.is_file():
        ALIAS_FILE.write_text(json.dumps(DEFAULT_ALIASES, ensure_ascii=False, indent=2), encoding="utf-8")
        return dict(DEFAULT_ALIASES)
    try:
        raw = json.loads(ALIAS_FILE.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else dict(DEFAULT_ALIASES)
    except Exception:
        return dict(DEFAULT_ALIASES)


def save_aliases(data: Dict[str, List[str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ALIAS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run_alias(name: str) -> str:
    aliases = load_aliases()
    key = (name or "").strip().lower()
    if key not in aliases:
        return f"Makro bulunamadı: '{key}' (kayıtlılar: {', '.join(aliases.keys())})"
    steps = aliases[key]
    results = [f"Makro çalıştırıldı -> '{key}' ({len(steps)} adım):"]
    from intent_bus import dispatch_intent as try_local_intent
    for s in steps:
        if s.strip().lower() == key:
            continue
        out = try_local_intent(s)
        results.append(f"  * {s} -> {(str(out).splitlines()[0] if out else 'tamam')}")
    return "\n".join(results)


def format_aliases() -> str:
    aliases = load_aliases()
    lines = ["Kayıtlı Makrolar (data/aliases.json):"]
    for k, v in aliases.items():
        lines.append(f"- {k}: " + " -> ".join(v))
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_aliases())