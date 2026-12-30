# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Config Manager: Merkezi ayar ve şema doğrulayıcı (sıfır API)."""

import json
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CONFIG_FILE = DATA_DIR / "config.json"

DEFAULTS: Dict[str, Any] = {
    "hyper_loop_interval_sec": 30,
    "code_runner_timeout_sec": 5,
    "hud_host": "127.0.0.1",
    "hud_port": 8770,
    "log_max_bytes": 5 * 1024 * 1024,
    "focus_default_minutes": 50,
}


def load_config() -> Dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.is_file():
        try:
            raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k, default_val in DEFAULTS.items():
                    if k in raw and isinstance(raw[k], type(default_val)):
                        cfg[k] = raw[k]
        except Exception:
            pass
    else:
        save_config(cfg)
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def get(key: str, default: Any = None) -> Any:
    return load_config().get(key, default)


def set_value(key: str, value: Any) -> str:
    if key not in DEFAULTS:
        return f"Bilinmeyen ayar anahtarı: {key} (geçerliler: {', '.join(DEFAULTS.keys())})"
    expected = type(DEFAULTS[key])
    try:
        typed = expected(value)
    except Exception:
        return f"Tip hatası: '{key}' için {expected.__name__} bekleniyor."
    cfg = load_config()
    cfg[key] = typed
    save_config(cfg)
    return f"Ayar güncellendi: {key} = {typed}"


def format_config_status() -> str:
    cfg = load_config()
    lines = ["Merkezi Ayarlar (data/config.json):"]
    for k, v in cfg.items():
        lines.append(f"- {k}: {v}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_config_status())