# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık yerel hızlı not alma, listeleme ve arama."""

import datetime
import json
from pathlib import Path
from typing import Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
NOTES_FILE = DATA_DIR / "quick_notes.json"


def _load_notes() -> List[Dict[str, str]]:
    if not NOTES_FILE.is_file():
        return []
    try:
        data = json.loads(NOTES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_notes(notes: List[Dict[str, str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    NOTES_FILE.write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")


def add_note(text: str) -> Tuple[bool, str]:
    clean = (text or "").strip()
    if not clean:
        return False, "Kaydedilecek not metni boş."
    notes = _load_notes()
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    notes.append({"ts": stamp, "text": clean})
    _save_notes(notes)
    return True, f"Not kaydedildi ({stamp}): {clean}"


def list_recent_notes(limit: int = 5) -> str:
    notes = _load_notes()
    if not notes:
        return "Henüz kayıtlı bir hızlı not yok."
    recent = notes[-max(1, limit):][::-1]
    lines = [f"Son {len(recent)} Hızlı Not:"]
    for i, n in enumerate(recent, 1):
        lines.append(f"{i}. [{n.get('ts', '')}] {n.get('text', '')}")
    return "\n".join(lines)


def search_notes(query: str) -> str:
    q = (query or "").strip().lower()
    if not q:
        return "Aranacak kelimeyi belirtmelisin."
    notes = _load_notes()
    hits = [n for n in notes if q in n.get("text", "").lower()]
    if not hits:
        return f"'{query}' içeren bir not bulunamadı."
    lines = [f"'{query}' için {len(hits)} not bulundu:"]
    for n in hits[-10:][::-1]:
        lines.append(f"- [{n.get('ts', '')}] {n.get('text', '')}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(f"[OK] note_pad.py hazir (dosya: {NOTES_FILE}).")
