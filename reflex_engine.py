# -*- coding: utf-8 -*-
"""Akıllı refleks ve otomasyon motoru: gece modu, CPU/RAM uyarısı, idle/dönüş takibi."""

import time
from datetime import datetime
from typing import Dict, List

import settings

_LAST_ACTIVE_TS: float = time.time()
_IS_IDLE: bool = False
_LAST_ALERT_TS: Dict[str, float] = {}


def touch_activity() -> List[str]:
    """Kullanıcı etkileşimi olduğunda çağrılır; idle'dan dönüyorsa karşılama döndürür."""
    global _LAST_ACTIVE_TS, _IS_IDLE
    msgs: List[str] = []
    was_idle = _IS_IDLE
    _LAST_ACTIVE_TS = time.time()
    _IS_IDLE = False
    if was_idle:
        settings.set_state("eye_mood", "mutlu")
        msgs.append("Tekrar hoş geldin!")
    return msgs


def evaluate_reflexes(now: datetime = None, idle_threshold_sec: int = 1800) -> List[Dict[str, str]]:
    """Düzenli döngüde çağrılır; tetiklenen refleks uyarılarını döndürür."""
    global _IS_IDLE
    now = now or datetime.now()
    alerts: List[Dict[str, str]] = []
    ts_now = time.time()

    # 1. Gece / uykulu göz refleksi (23:30 - 07:00)
    hm = now.hour * 60 + now.minute
    if hm >= 23 * 60 + 30 or hm < 7 * 60:
        if settings.get_state("eye_mood") not in ("uyuyan", "sleepy", "sleep"):
            settings.set_state("eye_mood", "uyuyan")
        if not settings.get_state("silent_mode"):
            if ts_now - _LAST_ALERT_TS.get("night_mode", 0) > 21600:
                _LAST_ALERT_TS["night_mode"] = ts_now
                alerts.append({"type": "reflex", "title": "Gece Modu", "body": "Geç saat olduğu için gözler uyku moduna alındı."})

    # 2. Hareketsizlik (idle) refleksi
    if not _IS_IDLE and (ts_now - _LAST_ACTIVE_TS) >= idle_threshold_sec:
        _IS_IDLE = True
        settings.set_state("eye_mood", "uyuyan")
        alerts.append({"type": "reflex", "title": "Uyku Modu", "body": "Uzun süredir işlem yok, bekleme moduna geçildi."})

    # 3. CPU / RAM şişme uyarısı (psutil varsa)
    try:
        import psutil
        ram_pct = psutil.virtual_memory().percent
        cpu_pct = psutil.cpu_percent(interval=0.1)
        if ram_pct >= 88.0 and (ts_now - _LAST_ALERT_TS.get("ram_high", 0) > 900):
            _LAST_ALERT_TS["ram_high"] = ts_now
            msg = f"RAM kullanımı %{ram_pct:.0f} seviyesine çıktı."
            alerts.append({"type": "reflex", "title": "Yüksek RAM", "body": msg})
            try:
                settings.push_ui_alert(msg, level="warn")
            except Exception:
                pass
        if cpu_pct >= 92.0 and (ts_now - _LAST_ALERT_TS.get("cpu_high", 0) > 900):
            _LAST_ALERT_TS["cpu_high"] = ts_now
            msg = f"CPU kullanımı %{cpu_pct:.0f} seviyesinde."
            alerts.append({"type": "reflex", "title": "Yüksek CPU", "body": msg})
    except Exception:
        pass

    return alerts
