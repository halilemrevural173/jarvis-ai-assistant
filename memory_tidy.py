# -*- coding: utf-8 -*-
"""Hafıza bakımı: tekrarlı kayıt tarama, eski sohbet içe aktarma ve SQLite ölçek raporu."""

import json
import os
import sqlite3
from typing import Dict, List, Tuple


def db_scale_report(db_path: str = "robot_memory.db") -> Dict[str, object]:
    """SQLite veritabanı boyutunu ve tablo satır sayılarını raporlar."""
    if not os.path.exists(db_path):
        # Klasördeki ilk .db dosyasını dene
        for fn in os.listdir("."):
            if fn.endswith(".db"):
                db_path = fn
                break
    if not os.path.exists(db_path):
        return {"ok": False, "error": "Veritabanı dosyası bulunamadı."}

    size_mb = round(os.path.getsize(db_path) / (1024 * 1024), 2)
    tables: Dict[str, int] = {}
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        for (tbl,) in cur.fetchall():
            try:
                safe_tbl = str(tbl).replace('"', '""')
                cur.execute(f'SELECT COUNT(*) FROM "{safe_tbl}"')
                tables[tbl] = int(cur.fetchone()[0])
            except Exception:
                tables[tbl] = -1
    finally:
        conn.close()

    recommendation = "SQLite şimdilik fazlasıyla yeterli." if size_mb < 100 else "Veri büyümüş, PostgreSQL/dış DB geçişi düşünülebilir."
    return {"ok": True, "db_path": db_path, "size_mb": size_mb, "tables": tables, "recommendation": recommendation}


def import_chat_file(file_path: str) -> Dict[str, object]:
    """Eski .txt veya .json sohbet dökümünü okuyup satır/mesaj özetini döndürür."""
    if not os.path.exists(file_path):
        return {"ok": False, "error": f"Dosya bulunamadı: {file_path}"}
    ext = os.path.splitext(file_path)[1].lower()
    messages: List[str] = []
    if ext == ".json":
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    txt = str(item.get("text") or item.get("content") or "").strip()
                    if txt:
                        messages.append(txt[:500])
                elif isinstance(item, str) and item.strip():
                    messages.append(item.strip()[:500])
    else:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for ln in f:
                s = ln.strip()
                if s:
                    messages.append(s[:500])
    return {"ok": True, "file": file_path, "count": len(messages), "sample": messages[:5]}


def find_duplicate_lines(lines: List[str]) -> List[Tuple[str, int]]:
    """Tekrar eden hafıza/tercih satırlarını sayılarıyla döndürür."""
    counts: Dict[str, int] = {}
    for ln in lines:
        key = " ".join((ln or "").lower().split())
        if len(key) < 4:
            continue
        counts[key] = counts.get(key, 0) + 1
    return sorted([(k, v) for k, v in counts.items() if v > 1], key=lambda x: -x[1])
