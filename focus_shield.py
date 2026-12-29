# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Focus Shield: Odak/Pomodoro blok yöneticisi ve süre kaydı (sıfır API)."""

import datetime
import json
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATE_FILE = DATA_DIR / "focus_state.json"


def _load() -> Dict[str, Any]:
    if not STATE_FILE.is_file():
        return {"active": False, "label": "", "start_ts": "", "minutes": 50}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"active": False, "label": "", "start_ts": "", "minutes": 50}


def _save(st: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def start_focus(label: str = "YKS Çalışma Bloğu", minutes: int = 50) -> str:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st = {"active": True, "label": label, "start_ts": now, "minutes": max(5, int(minutes))}
    _save(st)
    try:
        from mem_os import write_tier
        write_tier("working", f"Focus Shield başladı: {label} ({st['minutes']} dk)")
    except Exception:
        pass
    return f"Focus Shield AKTİF: '{label}' ({st['minutes']} dk) — Başlangıç: {now}"


def stop_focus() -> str:
    st = _load()
    if not st.get("active"):
        return "Focus Shield zaten pasif."
    st["active"] = False
    _save(st)
    return f"Focus Shield kapatıldı: '{st.get('label', '-')}' tamamlandı."


def format_focus_status() -> str:
    st = _load()
    if st.get("active"):
        return f"Focus Shield: AKTİF -> '{st.get('label')}' ({st.get('minutes')} dk, başlangıç: {st.get('start_ts')})"
    return "Focus Shield: PASİF (başlatmak için: 'odak modu başlat')"


if __name__ == "__main__":
    print(format_focus_status())