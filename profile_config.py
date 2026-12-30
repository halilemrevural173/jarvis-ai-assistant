# -*- coding: utf-8 -*-
"""Kişisel varsayılanları config.json dosyasından yükleyen yardımcı."""

import json
from pathlib import Path
from typing import Any, Dict

_ROOT = Path(__file__).resolve().parent
_DEFAULTS: Dict[str, Any] = {
    "default_city": "Istanbul",
    "favorite_team": "Galatasaray",
    "favorite_team_aliases": ["gs", "galatasaray"],
    "exam_label": "Sinav",
    "exam_target_date": "2027-06-19 10:15",
    "focus_block_label": "Calisma Blogu",
}


def load_profile_config() -> Dict[str, Any]:
    """Önce config.json, yoksa config.example.json okur; eksikleri varsayılanla doldurur."""
    cfg = dict(_DEFAULTS)
    for name in ("config.example.json", "config.json"):
        p = _ROOT / name
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8-sig"))
                if isinstance(data, dict):
                    cfg.update({k: v for k, v in data.items() if v is not None})
            except Exception:
                pass
    return cfg


PROFILE = load_profile_config()