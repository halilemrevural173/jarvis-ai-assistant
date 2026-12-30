# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Zamansal & İlişkisel Kişisel Bilgi Grafiği (SQLite, sıfır API)."""

import datetime
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "memory_graph.db"


def _emit_safe(topic: str, payload: Dict) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="memory_graph")
    except Exception:
        pass


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS edges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            relation TEXT NOT NULL,
            object TEXT NOT NULL,
            ts TEXT NOT NULL
        )
        """
    )
    con.commit()
    return con


def add_edge(subject: str, relation: str, obj: str) -> Tuple[bool, str]:
    s, r, o = (subject or "").strip(), (relation or "").strip(), (obj or "").strip()
    if not (s and r and o):
        return False, "Eksik bilgi. Format: hatırla: özne | ilişki | nesne"
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    con = _conn()
    try:
        con.execute(
            "INSERT INTO edges (subject, relation, object, ts) VALUES (?, ?, ?, ?)",
            (s, r, o, ts),
        )
        con.commit()
    finally:
        con.close()
    _emit_safe("memory_graph.added", {"subject": s, "relation": r, "object": o})
    return True, f"Bilgi grafiğine eklendi: ({s}) --[{r}]--> ({o})"


def query_graph(keyword: str, limit: int = 10) -> str:
    q = (keyword or "").strip().lower()
    if not q:
        return "Aranacak kelimeyi belirtmelisin (örnek: 'grafikte ara: local_router')."
    like = f"%{q}%"
    con = _conn()
    try:
        rows = con.execute(
            "SELECT subject, relation, object, ts FROM edges "
            "WHERE lower(subject) LIKE ? OR lower(relation) LIKE ? OR lower(object) LIKE ? "
            "ORDER BY id DESC LIMIT ?",
            (like, like, like, max(1, limit)),
        ).fetchall()
    finally:
        con.close()
    if not rows:
        return f"Bilgi grafiğinde '{keyword}' ile eşleşen bir ilişki bulunamadı."
    lines = [f"Bilgi Grafiği Sonuçları ('{keyword}'):"]
    for s, r, o, ts in rows:
        lines.append(f"- [{ts}] {s} --[{r}]--> {o}")
    return "\n".join(lines)


def format_graph_status() -> str:
    con = _conn()
    try:
        total = con.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        nodes = con.execute(
            "SELECT COUNT(*) FROM ("
            "  SELECT lower(subject) AS n FROM edges "
            "  UNION "
            "  SELECT lower(object) AS n FROM edges"
            ")"
        ).fetchone()[0]
        recent = con.execute(
            "SELECT subject, relation, object, ts FROM edges ORDER BY id DESC LIMIT 5"
        ).fetchall()
    finally:
        con.close()

    lines = [
        "Kişisel Bilgi Grafiği (Memory Graph):",
        f"- Toplam ilişki (kenar): {total} | Benzersiz varlık (düğüm): {nodes}",
    ]
    if recent:
        lines.append("- Son kayıtlar:")
        for s, r, o, ts in recent:
            lines.append(f"  * [{ts}] {s} --[{r}]--> {o}")
    return "\n".join(lines)


if __name__ == "__main__":
    add_edge("jarvis", "kullanir", "event_bus")
    add_edge("jarvis", "hedefi", "yerel otonom cekirdek")
    print(format_graph_status())
    print(query_graph("jarvis"))