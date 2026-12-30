# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Clipboard History: Son 30 pano kaydı ve hızlı arama (sıfır API)."""

import datetime
import json
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
HIST_FILE = DATA_DIR / "clipboard_history.json"
MAX_ITEMS = 30


def _load() -> List[Dict[str, str]]:
    if not HIST_FILE.is_file():
        return []
    try:
        raw = json.loads(HIST_FILE.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else []
    except Exception:
        return []


def _save(items: List[Dict[str, str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HIST_FILE.write_text(json.dumps(items[:MAX_ITEMS], ensure_ascii=False, indent=2), encoding="utf-8")


def capture_current() -> str:
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        try:
            txt = str(r.clipboard_get()).strip()
        finally:
            r.destroy()
    except Exception:
        return "Pano boş veya okunamadı."

    if not txt:
        return "Pano boş."

    items = _load()
    if items and items[0].get("text") == txt:
        return "Pano zaten güncel kayıtta."
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    items.insert(0, {"ts": ts, "text": txt[:2000]})
    _save(items)
    return f"Pano kaydedildi ({len(txt)} karakter). Toplam kayıt: {min(len(items), MAX_ITEMS)}"


def search_history(query: str = "") -> str:
    items = _load()
    if not items:
        return "Pano geçmişi henüz boş."
    q = (query or "").strip().lower()
    hits = [it for it in items if not q or q in it.get("text", "").lower()]
    if not hits:
        return f"'{query}' için pano geçmişinde eşleşme yok."
    lines = [f"Pano Geçmişi ({len(hits)} kayıt, ilk 6):"]
    for it in hits[:6]:
        snippet = it.get("text", "").replace("\n", " ")[:70]
        lines.append(f"  * [{it.get('ts', '-')}] {snippet}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(capture_current())
    print(search_history())