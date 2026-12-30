# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Focus Shield: Odak/Pomodoro blok yöneticisi ve süre kaydı (sıfır API)."""

import datetime
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATE_FILE = DATA_DIR / "focus_state.json"


def _parse_minutes(value: Any, default: int = 50) -> int:
    try:
        mins = int(value)
    except (TypeError, ValueError):
        mins = default
    return max(5, min(480, mins))


def _load() -> Dict[str, Any]:
    if not STATE_FILE.is_file():
        return {"active": False, "label": "", "start_ts": "", "start_epoch": 0.0, "minutes": 50}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"active": False, "label": "", "start_ts": "", "start_epoch": 0.0, "minutes": 50}
    except Exception:
        return {"active": False, "label": "", "start_ts": "", "start_epoch": 0.0, "minutes": 50}


def _save(st: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(STATE_FILE.suffix + ".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(tmp), str(STATE_FILE))


def _resolve_start_epoch(st: Dict[str, Any]) -> Optional[float]:
    ep = st.get("start_epoch")
    if isinstance(ep, (int, float)) and ep > 0:
        return float(ep)
    raw_ts = str(st.get("start_ts", "")).strip()
    if raw_ts:
        try:
            return datetime.datetime.strptime(raw_ts, "%Y-%m-%d %H:%M:%S").timestamp()
        except ValueError:
            return None
    return None


def start_focus(label: str = "YKS Çalışma Bloğu", minutes: int = 50) -> str:
    clean_label = (label or "YKS Çalışma Bloğu").strip()
    dur = _parse_minutes(minutes, default=50)
    now_dt = datetime.datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    st = {
        "active": True,
        "label": clean_label,
        "start_ts": now_str,
        "start_epoch": now_dt.timestamp(),
        "minutes": dur,
    }
    _save(st)
    try:
        from mem_os import write_tier
        write_tier("working", f"Focus Shield başladı: {clean_label} ({dur} dk)")
    except Exception:
        pass
    return f"Focus Shield AKTİF: '{clean_label}' ({dur} dk) — Başlangıç: {now_str}"


def stop_focus() -> str:
    st = _load()
    if not st.get("active"):
        return "Focus Shield zaten pasif."
    start_ep = _resolve_start_epoch(st)
    elapsed_min = max(0.0, (time.time() - start_ep) / 60.0) if start_ep else 0.0
    st["active"] = False
    st["end_ts"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st["elapsed_min"] = round(elapsed_min, 1)
    _save(st)
    return f"Focus Shield kapatıldı: '{st.get('label', '-')}' ({elapsed_min:.1f} dk sürdü)."


def format_focus_status() -> str:
    st = _load()
    if not st.get("active"):
        return "Focus Shield: PASİF (başlatmak için: 'odak modu başlat')"
    mins = _parse_minutes(st.get("minutes", 50))
    start_ep = _resolve_start_epoch(st)
    if start_ep is not None:
        elapsed_sec = max(0.0, time.time() - start_ep)
        rem_sec = (mins * 60.0) - elapsed_sec
        if rem_sec <= 0:
            over_min = int(abs(rem_sec) // 60)
            return (
                f"Focus Shield: SÜRE DOLDU -> '{st.get('label')}' "
                f"({mins} dk, +{over_min} dk aşıldı, başlangıç: {st.get('start_ts')})"
            )
        rem_m, rem_s = divmod(int(rem_sec), 60)
        return (
            f"Focus Shield: AKTİF -> '{st.get('label')}' "
            f"(kalan: {rem_m} dk {rem_s} sn / {mins} dk, başlangıç: {st.get('start_ts')})"
        )
    return f"Focus Shield: AKTİF -> '{st.get('label')}' ({mins} dk, başlangıç: {st.get('start_ts')})"


if __name__ == "__main__":
    print(format_focus_status())