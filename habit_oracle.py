# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Alışkanlık & Öngörü Motoru (SQLite zaman/frekans modeli, sıfır API)."""

import datetime
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "habit_oracle.db"

_SUBSCRIBED = False


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="habit_oracle")
    except Exception:
        pass


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hour INTEGER NOT NULL,
            weekday INTEGER NOT NULL,
            activity TEXT NOT NULL,
            ts TEXT NOT NULL
        )
        """
    )
    con.commit()
    return con


def record_activity(activity: str, hour: int = -1) -> Tuple[bool, str]:
    act = (activity or "").strip().lower()
    if not act:
        return False, "Kaydedilecek aktivite boş olamaz."
    now = datetime.datetime.now()
    hr = now.hour if hour < 0 else (int(hour) % 24)
    wd = now.weekday()
    ts = now.strftime("%Y-%m-%d %H:%M")

    con = _conn()
    try:
        con.execute(
            "INSERT INTO events (hour, weekday, activity, ts) VALUES (?, ?, ?, ?)",
            (hr, wd, act, ts),
        )
        con.commit()
    finally:
        con.close()

    _emit_safe("habit_oracle.recorded", {"hour": hr, "activity": act})
    return True, f"Alışkanlık kaydedildi: saat {hr:02d}:00 -> '{act}'"


def _on_bus_event(event: Dict[str, Any]) -> None:
    topic = str(event.get("topic", "")).lower()
    if topic in ("swarm.started", "workspace.changed", "cortex.decision"):
        record_activity(topic)


def attach_to_event_bus() -> bool:
    global _SUBSCRIBED
    if _SUBSCRIBED:
        return True
    try:
        from event_bus import on
        on("*", _on_bus_event)
        _SUBSCRIBED = True
        return True
    except Exception:
        return False


def predict_for_hour(hour: int = -1) -> Dict[str, Any]:
    now = datetime.datetime.now()
    hr = now.hour if hour < 0 else (int(hour) % 24)
    con = _conn()
    try:
        rows = con.execute(
            "SELECT activity, COUNT(*) AS cnt FROM events WHERE hour = ? "
            "GROUP BY activity ORDER BY cnt DESC",
            (hr,),
        ).fetchall()
    finally:
        con.close()

    if not rows:
        return {"hour": hr, "prediction": None, "confidence": 0, "total": 0}

    total = sum(r[1] for r in rows)
    top_act, top_cnt = rows[0]
    conf = int(round((top_cnt / max(1, total)) * 100))
    return {
        "hour": hr,
        "prediction": top_act,
        "confidence": conf,
        "total": total,
        "alternatives": rows[1:3],
    }


def format_habit_prediction(hour: int = -1) -> str:
    p = predict_for_hour(hour)
    hr = p["hour"]
    if not p["prediction"]:
        return f"Saat {hr:02d}:00 için henüz yeterli alışkanlık verisi yok."
    lines = [
        f"Alışkanlık Öngörüsü (Saat {hr:02d}:00):",
        f"- En olası aktivite: '{p['prediction']}' (%{p['confidence']} güven, {p['total']} gözlem)",
    ]
    if p.get("alternatives"):
        alt_str = ", ".join(f"{a} ({c}x)" for a, c in p["alternatives"])
        lines.append(f"- Diğer olasılıklar: {alt_str}")
    return "\n".join(lines)


def format_habit_report() -> str:
    attach_to_event_bus()
    con = _conn()
    try:
        total = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        top_hours = con.execute(
            "SELECT hour, activity, COUNT(*) AS cnt FROM events "
            "GROUP BY hour, activity ORDER BY cnt DESC LIMIT 6"
        ).fetchall()
    finally:
        con.close()

    lines = [
        "Alışkanlık & Öngörü Motoru (Habit Oracle):",
        f"- Toplam gözlem: {total} | Event Bus bağlantısı: {'aktif' if _SUBSCRIBED else 'pasif'}",
    ]
    if top_hours:
        lines.append("- Öne çıkan saatlik kalıplar:")
        for hr, act, cnt in top_hours:
            lines.append(f"  * {hr:02d}:00 -> {act} ({cnt} kez)")
    lines.append(format_habit_prediction())
    return "\n".join(lines)


if __name__ == "__main__":
    record_activity("kodlama / gelistirme")
    record_activity("kodlama / gelistirme")
    record_activity("yks calisma")
    print(format_habit_report())