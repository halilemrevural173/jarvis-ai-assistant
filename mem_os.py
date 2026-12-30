# -*- coding: utf-8 -*-
"""Robot Core v35.10 — MemOS: 3 Katmanlı Hiyerarşik Hafıza (Core / Working / Archival, sıfır API)."""

import datetime
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "mem_os.db"


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="mem_os")
    except Exception:
        pass


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS memory_blocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tier TEXT NOT NULL,
            key TEXT DEFAULT '',
            content TEXT NOT NULL,
            ts TEXT NOT NULL
        )
        """
    )
    con.commit()
    return con


def write_tier(tier: str, content: str, key: str = "") -> Tuple[bool, str]:
    t = (tier or "working").strip().lower()
    if t not in ("core", "working", "archival"):
        t = "working"
    clean = (content or "").strip()
    if not clean:
        return False, "Kaydedilecek içerik boş olamaz."
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    con = _conn()
    try:
        con.execute(
            "INSERT INTO memory_blocks (tier, key, content, ts) VALUES (?, ?, ?, ?)",
            (t, (key or "").strip(), clean, ts),
        )
        con.commit()
    finally:
        con.close()

    _emit_safe("mem_os.written", {"tier": t, "len": len(clean)})
    return True, f"MemOS [{t}] katmanına yazıldı: {clean[:80]}"


def read_tier(tier: str = "core", limit: int = 8) -> List[Dict[str, Any]]:
    t = (tier or "core").strip().lower()
    con = _conn()
    try:
        rows = con.execute(
            "SELECT id, key, content, ts FROM memory_blocks WHERE tier = ? ORDER BY id DESC LIMIT ?",
            (t, max(1, limit)),
        ).fetchall()
    finally:
        con.close()
    return [{"id": r[0], "key": r[1], "content": r[2], "ts": r[3]} for r in rows]


def compact_working_to_archival(keep_last: int = 10) -> Tuple[bool, str]:
    """Working katmanında keep_last dışındaki eski kayıtları Archival'a taşır ve semantic_memory'ye indeksler."""
    con = _conn()
    moved = 0
    try:
        rows = con.execute(
            "SELECT id, content FROM memory_blocks WHERE tier = 'working' ORDER BY id DESC"
        ).fetchall()
        old_rows = rows[max(0, keep_last):]
        for row_id, content in old_rows:
            con.execute("UPDATE memory_blocks SET tier = 'archival' WHERE id = ?", (row_id,))
            try:
                from semantic_memory import add_memory
                add_memory(content, tag="mem_os_archive")
            except Exception:
                pass
            moved += 1
        con.commit()
    finally:
        con.close()

    _emit_safe("mem_os.archived", {"moved": moved})
    return True, f"Hafıza sıkıştırma tamamlandı: {moved} kayıt Working -> Archival katmanına taşındı."


def format_memos_status() -> str:
    con = _conn()
    try:
        counts = dict(
            con.execute("SELECT tier, COUNT(*) FROM memory_blocks GROUP BY tier").fetchall()
        )
    finally:
        con.close()
    c_cnt = counts.get("core", 0)
    w_cnt = counts.get("working", 0)
    a_cnt = counts.get("archival", 0)

    lines = [
        "Hiyerarşik Hafıza (MemOS) Durumu:",
        f"- Core (Çekirdek): {c_cnt} | Working (Çalışma): {w_cnt} | Archival (Arşiv): {a_cnt}",
    ]
    core_items = read_tier("core", limit=3)
    if core_items:
        lines.append("- Son Çekirdek (Core) kayıtlar:")
        for item in core_items:
            lines.append(f"  * [{item['ts']}] {item['content'][:70]}")
    return "\n".join(lines)


if __name__ == "__main__":
    write_tier("core", "Tüm yeni modüller sıfır API ve BOM'suz UTF-8 olmalı.", key="kural")
    write_tier("working", "flight_recorder ve mem_os katmanları entegre ediliyor.")
    print(format_memos_status())