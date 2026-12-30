# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Daily Digest: Günlük özet raporu üretici (sıfır API)."""

import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DIGEST_DIR = BASE_DIR / "data" / "digests"


def build_daily_digest() -> str:
    today = datetime.date.today().isoformat()
    sections = [f"# Jarvis Günlük Özet — {today}", ""]

    for title, mod, fn in [
        ("Odak Durumu (Focus Shield)", "focus_shield", "format_focus_status"),
        ("Kalp Atışı (Hyper Loop)", "hyper_loop", "format_loop_status"),
        ("Hiyerarşik Hafıza (MemOS)", "mem_os", "format_memos_status"),
        ("Kara Kutu (Flight Recorder)", "flight_recorder", "format_flight_report"),
    ]:
        try:
            body = getattr(__import__(mod), fn)()
        except Exception as exc:
            body = f"(okunamadı: {exc})"
        sections.append(f"## {title}")
        sections.append(body)
        sections.append("")

    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    out_file = DIGEST_DIR / f"{today}.md"
    out_file.write_text("\n".join(sections), encoding="utf-8")
    return f"Günlük Özet kaydedildi: data/digests/{today}.md"


if __name__ == "__main__":
    print(build_daily_digest())