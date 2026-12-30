# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık SQLite FTS5 yerel bilgi tabanı (RAG)."""

import os
import sqlite3
from pathlib import Path
from typing import Iterable, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "local_rag.db"

ALLOWED_EXTS = {".txt", ".md", ".py", ".json", ".csv"}
IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}


def _get_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(path, name, content)"
    )
    return conn


def index_folder(folder: Path = BASE_DIR, max_file_bytes: int = 400_000) -> Tuple[int, str]:
    """Verilen klasördeki metin/kod dosyalarını FTS5 veritabanına indeksler."""
    count = 0
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM docs")
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            for fn in files:
                p = Path(root) / fn
                if p.suffix.lower() not in ALLOWED_EXTS:
                    continue
                try:
                    if p.stat().st_size > max_file_bytes:
                        continue
                    text = p.read_text(encoding="utf-8", errors="ignore")
                    if not text.strip():
                        continue
                    conn.execute(
                        "INSERT INTO docs (path, name, content) VALUES (?, ?, ?)",
                        (str(p), p.name, text),
                    )
                    count += 1
                except Exception:
                    continue
        conn.commit()
    finally:
        conn.close()
    return count, f"Yerel RAG indeksi güncellendi: {count} dosya tarandı."


def search_rag(query: str, limit: int = 5) -> str:
    """FTS5 üzerinden indeksli dosyalarda hızlı arama yapar."""
    q = (query or "").strip()
    if not q:
        return "Aranacak kelimeyi belirtmelisin."
    if not DB_PATH.is_file():
        index_folder()
    conn = _get_conn()
    try:
        safe_q = '"' + q.replace('"', '""') + '"'
        rows = conn.execute(
            "SELECT name, path, snippet(docs, 2, '[', ']', '...', 18) "
            "FROM docs WHERE docs MATCH ? LIMIT ?",
            (safe_q, limit),
        ).fetchall()
    except Exception as exc:
        return f"RAG arama hatası: {exc}"
    finally:
        conn.close()

    if not rows:
        return f"Yerel bilgi tabanında '{q}' ile eşleşen bir içerik bulunamadı."

    lines = [f"Yerel Bilgi Tabanı Sonuçları ('{q}'):"]
    for name, path, snip in rows:
        clean_snip = " ".join((snip or "").split())
        lines.append(f"- {name}: {clean_snip}")
    return "\n".join(lines)


if __name__ == "__main__":
    n, msg = index_folder()
    print(f"[OK] {msg}")
    print(search_rag("try_local_intent", limit=3))
