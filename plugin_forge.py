# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Plugin Forge: plugins/ klasöründen sıcak yüklenebilir eklenti motoru (sıfır API)."""

import importlib.util
from pathlib import Path
from typing import Any, Callable, Dict

BASE_DIR = Path(__file__).resolve().parent
PLUGIN_DIR = BASE_DIR / "plugins"
_LOADED: Dict[str, Callable[..., Any]] = {}


def reload_plugins() -> str:
    PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
    _LOADED.clear()
    errors = []
    for p in sorted(PLUGIN_DIR.glob("*.py")):
        if p.name.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"jarvis_plugin_{p.stem}", str(p))
            if not spec or not spec.loader:
                continue
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, "run") and callable(mod.run):
                _LOADED[p.stem] = mod.run
        except Exception as exc:
            errors.append(f"{p.name}: {exc}")
    msg = f"Plugin Forge: {len(_LOADED)} eklenti yüklendi ({', '.join(_LOADED.keys()) or 'henüz yok'})."
    if errors:
        msg += " Hatalar: " + "; ".join(errors[:5])
    return msg


def format_plugin_status() -> str:
    if not _LOADED:
        return reload_plugins()
    return f"Plugin Forge Durumu: {len(_LOADED)} aktif eklenti -> {', '.join(_LOADED.keys())}"


if __name__ == "__main__":
    print(reload_plugins())