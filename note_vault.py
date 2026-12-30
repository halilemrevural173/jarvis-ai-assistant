# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Note Vault: Tarih damgalı yerel Markdown not kasası (sıfır API)."""

import datetime
from pathlib import Path
from typing import List

BASE_DIR = Path(__file__).resolve().parent
NOTES_DIR = BASE_DIR / "data" / "notes"


def add_note(text: str) -> str:
    body = (text or "").strip()
    if not body:
        return "Kaydedilecek not boş olamaz."
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    fpath = NOTES_DIR / f"{today}.md"
    with fpath.open("a", encoding="utf-8") as f:
        f.write(f"- [{ts}] {body}\n")
    try:
        from mem_os import write_tier
        write_tier("working", f"Not ({today}): {body[:120]}")
    except Exception:
        pass
    return f"Not kaydedildi: data/notes/{today}.md [{ts}]"


def search_notes(query: str = "") -> str:
    if not NOTES_DIR.is_dir():
        return "Not kasası henüz boş."
    q = (query or "").strip().lower()
    hits: List[str] = []
    for p in sorted(NOTES_DIR.glob("*.md"), reverse=True):
        try:
            for ln in p.read_text(encoding="utf-8").splitlines():
                if not q or q in ln.lower():
                    hits.append(f"[{p.stem}] {ln[:90]}")
        except Exception:
            continue
    if not hits:
        return f"'{query}' için notlarda eşleşme bulunamadı."
    return f"Not Kasası ({len(hits)} sonuç, ilk 8):\n" + "\n".join("  " + h for h in hits[:8])


if __name__ == "__main__":
    print(search_notes())