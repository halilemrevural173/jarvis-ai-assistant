# -*- coding: utf-8 -*-
"""Kişisel ve uygulama tercihlerini config.json üzerinden yöneten yardımcı."""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List

_ROOT = Path(__file__).resolve().parent
_EXAMPLE_PATH = _ROOT / "config.example.json"
_LOCAL_PATH = _ROOT / "config.json"

_DEFAULT_PREFERENCES: Dict[str, Any] = {
    "general": {
        "display_name": "",
        "language": "tr",
        "default_city": "Istanbul",
        "timezone": "Europe/Istanbul",
    },
    "sports": {
        "enabled": True,
        "sports": ["futbol"],
        "favorite_clubs": [],
        "favorite_leagues": [],
        "motorsport_series": [],
        "notify_before_minutes": 30,
    },
    "study": {
        "exam_label": "Sinav",
        "exam_target_date": "2027-06-19 10:15",
        "focus_block_label": "Calisma Blogu",
        "focus_minutes": 50,
    },
    "assistant": {
        "proactive_notifications": True,
        "voice_replies": True,
        "news_categories": ["teknoloji", "bilim", "ekonomi", "spor"],
    },
}

_DEFAULTS: Dict[str, Any] = {
    "default_city": "Istanbul",
    "favorite_team": "",
    "favorite_team_aliases": [],
    "exam_label": "Sinav",
    "exam_target_date": "2027-06-19 10:15",
    "focus_block_label": "Calisma Blogu",
    "preferences": deepcopy(_DEFAULT_PREFERENCES),
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        elif v is not None:
            out[k] = v
    return out


def _sync_flat_fields(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """preferences içindeki değerleri eski üst seviye anahtarlarla eşler."""
    prefs = cfg.setdefault("preferences", deepcopy(_DEFAULT_PREFERENCES))
    gen = prefs.setdefault("general", {})
    sp = prefs.setdefault("sports", {})
    st = prefs.setdefault("study", {})

    if gen.get("default_city"):
        cfg["default_city"] = str(gen["default_city"])
    clubs = sp.get("favorite_clubs") or []
    cfg["favorite_team"] = str(clubs[0]) if clubs else str(cfg.get("favorite_team") or "")
    if st.get("exam_label"):
        cfg["exam_label"] = str(st["exam_label"])
    if st.get("exam_target_date"):
        cfg["exam_target_date"] = str(st["exam_target_date"])
    if st.get("focus_block_label"):
        cfg["focus_block_label"] = str(st["focus_block_label"])
    return cfg


def load_profile_config() -> Dict[str, Any]:
    """Önce config.example.json, üstüne config.json okur; eksikleri varsayılanla doldurur."""
    cfg = deepcopy(_DEFAULTS)
    for path in (_EXAMPLE_PATH, _LOCAL_PATH):
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                if isinstance(data, dict):
                    cfg = _deep_merge(cfg, data)
            except Exception:
                pass
    return _sync_flat_fields(cfg)


def get_preferences() -> Dict[str, Any]:
    """Yalnızca yapılandırılmış preferences sözlüğünü döndürür."""
    return deepcopy(load_profile_config()["preferences"])


def get_sports_config() -> Dict[str, Any]:
    """Spor/kulüp/motor sporları tercihlerini döndürür."""
    return deepcopy(load_profile_config()["preferences"]["sports"])


def get_favorite_clubs() -> List[str]:
    """Seçili favori kulüp listesini döndürür."""
    raw = get_sports_config().get("favorite_clubs") or []
    return [str(x).strip() for x in raw if str(x).strip()]


def save_preferences(updates: Dict[str, Any]) -> Dict[str, Any]:
    """Tercihleri yerel config.json dosyasına atomik olarak kaydeder."""
    current = load_profile_config()
    if isinstance(updates, dict):
        merged_prefs = _deep_merge(current["preferences"], updates)
        current["preferences"] = merged_prefs
        current = _sync_flat_fields(current)

    tmp = _LOCAL_PATH.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(current, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    tmp.replace(_LOCAL_PATH)

    global PROFILE
    PROFILE.clear()
    PROFILE.update(current)
    return deepcopy(current["preferences"])


PROFILE = load_profile_config()