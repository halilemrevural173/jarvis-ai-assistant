# -*- coding: utf-8 -*-
"""Çoklu Oturum ve Hafıza Sıkıştırma (Token şişmesini önleyen otomatik özetleyici)."""

import sqlite3
from datetime import datetime
from typing import Callable, Dict, List, Optional


def ensure_compact_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS session_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            summary TEXT NOT NULL,
            msg_count INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def _fallback_summarize(messages: List[Dict[str, str]]) -> str:
    """Yerel model/API çevrimdışıysa sıfır maliyetli özet üretir."""
    snippets = []
    for m in messages[-6:]:
        role = "Sen" if m.get("role") == "user" else "Jarvis"
        txt = (m.get("content") or "").replace("\n", " ").strip()[:80]
        if txt:
            snippets.append(f"{role}: {txt}")
    return " | ".join(snippets)[:320]


def compact_session_messages(
    conn: sqlite3.Connection,
    session_id: str,
    messages: List[Dict[str, str]],
    keep_last: int = 8,
    summarize_fn: Optional[Callable[[str], str]] = None,
) -> Optional[str]:
    """Eski mesajları sıkıştırıp tek satırlık olgu olarak session_summaries tablosuna yazar."""
    if len(messages) <= keep_last:
        return None

    ensure_compact_table(conn)
    to_compact = messages[:-keep_last]
    raw_block = "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in to_compact)

    summary = ""
    if callable(summarize_fn):
        try:
            prompt = (
                "Aşağıdaki sohbet geçmişini tek kısa paragrafta, sadece önemli kararlar, "
                "tarihler ve tercihlerle Türkçe özetle:\n\n" + raw_block[:4000]
            )
            summary = (summarize_fn(prompt) or "").strip()
        except Exception:
            summary = ""

    if not summary:
        summary = _fallback_summarize(to_compact)

    conn.execute(
        "INSERT INTO session_summaries (session_id, summary, msg_count, created_at) VALUES (?, ?, ?, ?)",
        (session_id, summary, len(to_compact), datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    return summary
