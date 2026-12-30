# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Cluster Sync: Policy Guard korumalı kalıcı SQLite görev kuyruğu (sıfır API)."""

import datetime
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "cluster_queue.db"


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="cluster_sync")
    except Exception:
        pass


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device TEXT NOT NULL,
            command TEXT NOT NULL,
            risk_level INTEGER NOT NULL DEFAULT 1,
            needs_confirm INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            ts TEXT NOT NULL
        )
        """
    )
    con.commit()
    return con


def enqueue_task(command: str, device: str = "pc") -> Tuple[bool, str]:
    cmd = (command or "").strip()
    dev = (device or "pc").strip().lower()
    if not cmd:
        return False, "Kuyruğa eklenecek komut boş olamaz."

    risk_level = 1
    needs_confirm = 0
    try:
        from policy_guard import classify_action
        pol = classify_action(cmd)
        risk_level = int(pol.get("level", 1))
        needs_confirm = 1 if pol.get("needs_confirm") else 0
    except Exception:
        pass

    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = "blocked_confirm" if needs_confirm else "pending"

    con = _conn()
    try:
        cur = con.execute(
            "INSERT INTO tasks (device, command, risk_level, needs_confirm, status, ts) VALUES (?, ?, ?, ?, ?, ?)",
            (dev, cmd, risk_level, needs_confirm, status, ts),
        )
        tid = cur.lastrowid
        con.commit()
    finally:
        con.close()

    _emit_safe("cluster.enqueued", {"id": tid, "device": dev, "risk_level": risk_level, "status": status})
    if needs_confirm:
        return True, f"Görev #{tid} ({dev}) kuyruğa alındı ancak ONAY BEKLİYOR (Seviye {risk_level}): '{cmd}'"
    return True, f"Görev #{tid} ({dev}) kuyruğa eklendi [pending]: '{cmd}'"


def list_tasks(limit: int = 8) -> List[Dict[str, Any]]:
    con = _conn()
    try:
        rows = con.execute(
            "SELECT id, device, command, risk_level, status, ts FROM tasks ORDER BY id DESC LIMIT ?",
            (max(1, limit),),
        ).fetchall()
    finally:
        con.close()
    return [
        {"id": r[0], "device": r[1], "command": r[2], "risk_level": r[3], "status": r[4], "ts": r[5]}
        for r in rows
    ]


def format_cluster_status() -> str:
    con = _conn()
    try:
        counts = dict(con.execute("SELECT status, COUNT(*) FROM tasks GROUP BY status").fetchall())
    finally:
        con.close()
    items = list_tasks(limit=4)
    lines = [
        "Cluster Sync (Çapraz Cihaz Görev Kuyruğu):",
        f"- Bekleyen: {counts.get('pending', 0)} | Onay Bekleyen: {counts.get('blocked_confirm', 0)} | Tamamlanan: {counts.get('done', 0)}",
    ]
    if items:
        lines.append("- Son görevler:")
        for it in items:
            lines.append(f"  * #{it['id']} [{it['device']}] ({it['status']}, S{it['risk_level']}) -> {it['command'][:60]}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(enqueue_task("kod doktoru taraması yap", device="telefon")[1])
    print(enqueue_task("çöp kutusunu boşalt ve kapat", device="esp32")[1])
    print(format_cluster_status())