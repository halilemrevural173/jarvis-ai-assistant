# -*- coding: utf-8 -*-
"""Modül bazlı hata bekçisi (Self-Heal / Circuit Breaker) ve teşhis özeti."""

import time
from typing import Dict, List, Tuple

import settings

_ERROR_COUNTS: Dict[str, int] = {}
_OPEN_UNTIL: Dict[str, float] = {}
_LAST_ERRORS: Dict[str, str] = {}
_THRESHOLD = 3
_COOLDOWN_SEC = 180.0


def record_error(module_name: str, exc: Exception) -> bool:
    """Hatayı kaydeder. Eşik aşılırsa devreyi açar, UI uyarısı atar ve True döndürür."""
    cnt = _ERROR_COUNTS.get(module_name, 0) + 1
    _ERROR_COUNTS[module_name] = cnt
    err_txt = str(exc)[:180]
    _LAST_ERRORS[module_name] = err_txt
    settings.log_event(f"[SELF-HEAL] {module_name} hatası ({cnt}/{_THRESHOLD}): {err_txt}")

    if cnt >= _THRESHOLD:
        _OPEN_UNTIL[module_name] = time.time() + _COOLDOWN_SEC
        _ERROR_COUNTS[module_name] = 0
        msg = f"{module_name} arka arkaya {_THRESHOLD} kez hata verdi ({err_txt}). 3 dk beklemeye alındı."
        try:
            settings.push_ui_alert(f"Teşhis: {msg}", level="warn")
        except Exception:
            pass
        return True
    return False


def record_success(module_name: str) -> None:
    _ERROR_COUNTS[module_name] = 0
    _OPEN_UNTIL.pop(module_name, None)


def is_tripped(module_name: str) -> bool:
    until = _OPEN_UNTIL.get(module_name, 0.0)
    if until and time.time() < until:
        return True
    if until:
        _OPEN_UNTIL.pop(module_name, None)
    return False


def get_health_report() -> Dict[str, object]:
    now = time.time()
    tripped: List[Tuple[str, int]] = [
        (m, int(u - now)) for m, u in _OPEN_UNTIL.items() if u > now
    ]
    return {
        "tripped": [{"module": m, "retry_in_sec": s} for m, s in tripped],
        "last_errors": dict(_LAST_ERRORS),
    }
