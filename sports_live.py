# -*- coding: utf-8 -*-
"""API-Sports canlı veri çekici (tercih edilen kulüp/spor/motor sporları, kota korumalı önbellek & thread-safe)."""

import json
import threading
import time
import urllib.request
from typing import Any, Dict, Optional

import settings

_poll_lock = threading.Lock()
_last_poll_ts = 0.0
_cached_match: Optional[Dict[str, Any]] = None
_POLL_INTERVAL_SEC = 90  # 100 istek/gün ücretsiz kotayı korumak için

_last_f1_poll_ts = 0.0
_cached_f1: Optional[Dict[str, Any]] = None
_F1_POLL_INTERVAL_SEC = 6 * 3600  # 6 saat önbellek
_ERROR_RETRY_BACKOFF_SEC = 30.0


def _api_get(url: str, key: str, timeout: int = 8) -> Optional[Dict[str, Any]]:
    req = urllib.request.Request(url, headers={"x-apisports-key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        settings.log_event(f"[SPORTS] API hatası ({url}): {exc}")
        return None


def fetch_gs_live_match(force: bool = False) -> Optional[Dict[str, Any]]:
    """Seçili kulübün canlı maç durumunu proactive_rules.py formatında döndürür."""
    global _last_poll_ts, _cached_match
    key = getattr(settings, "API_SPORTS_KEY", "").strip()
    if not key:
        return None

    now = time.time()
    with _poll_lock:
        if not force and (now - _last_poll_ts) < _POLL_INTERVAL_SEC:
            return _cached_match
        cached_prev = _cached_match

    team_id = int(getattr(settings, "GS_TEAM_ID", 645))
    data = _api_get(
        f"https://v3.football.api-sports.io/fixtures?team={team_id}&live=all",
        key,
    )
    if data is None:
        # Ağ/API hatasında 90 sn yerine kısa bir bekleme sonrası yeniden dene
        with _poll_lock:
            _last_poll_ts = time.time() - (_POLL_INTERVAL_SEC - _ERROR_RETRY_BACKOFF_SEC)
            return cached_prev

    if not data.get("response"):
        with _poll_lock:
            _last_poll_ts = time.time()
            _cached_match = None
        return None

    fx = data["response"][0]
    fixture = fx.get("fixture", {})
    status_short = str(fixture.get("status", {}).get("short", "")).upper()
    elapsed = fixture.get("status", {}).get("elapsed")
    teams = fx.get("teams", {})
    goals = fx.get("goals", {})
    events = fx.get("events", []) or []

    home_name = teams.get("home", {}).get("name", "Ev Sahibi")
    away_name = teams.get("away", {}).get("name", "Deplasman")
    home_id = teams.get("home", {}).get("id")
    away_id = teams.get("away", {}).get("id")

    h_red = sum(1 for e in events if e.get("type") == "Card" and e.get("detail") == "Red Card" and e.get("team", {}).get("id") == home_id)
    a_red = sum(1 for e in events if e.get("type") == "Card" and e.get("detail") == "Red Card" and e.get("team", {}).get("id") == away_id)

    last_scorer = ""
    for e in reversed(events):
        if e.get("type") == "Goal":
            last_scorer = str(e.get("player", {}).get("name") or "").strip()
            break

    result = {
        "id": str(fixture.get("id", "")),
        "home": home_name,
        "away": away_name,
        "home_score": int(goals.get("home") or 0),
        "away_score": int(goals.get("away") or 0),
        "home_red": h_red,
        "away_red": a_red,
        "status": status_short,  # 1H, HT, 2H, ET, PEN, FT
        "minute": f"{elapsed}'" if elapsed is not None else "",
        "last_scorer": last_scorer,
    }
    with _poll_lock:
        _last_poll_ts = time.time()
        _cached_match = result
    return result


def fetch_f1_next_race(force: bool = False) -> Optional[Dict[str, Any]]:
    """API-Formula-1 üzerinden bir sonraki yarışı döndürür (6 saat önbellekli)."""
    global _last_f1_poll_ts, _cached_f1
    key = getattr(settings, "API_SPORTS_KEY", "").strip()
    if not key:
        return None

    now = time.time()
    with _poll_lock:
        if not force and _cached_f1 is not None and (now - _last_f1_poll_ts) < _F1_POLL_INTERVAL_SEC:
            return _cached_f1
        if not force and _last_f1_poll_ts > 0 and (now - _last_f1_poll_ts) < _F1_POLL_INTERVAL_SEC:
            return _cached_f1
        cached_prev = _cached_f1

    data = _api_get("https://v1.formula-1.api-sports.io/races?next=1", key)
    if data is None:
        with _poll_lock:
            _last_f1_poll_ts = time.time() - (_F1_POLL_INTERVAL_SEC - _ERROR_RETRY_BACKOFF_SEC)
            return cached_prev
    if not data.get("response"):
        with _poll_lock:
            _last_f1_poll_ts = time.time()
            _cached_f1 = None
        return None

    r = data["response"][0]
    result = {
        "id": str(r.get("id", "")),
        "competition": r.get("competition", {}).get("name", ""),
        "type": r.get("type", ""),
        "date": r.get("date", ""),
        "status": r.get("status", ""),
    }
    with _poll_lock:
        _last_f1_poll_ts = time.time()
        _cached_f1 = result
    return result
