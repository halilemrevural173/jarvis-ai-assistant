# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Plugin Forge: plugins/ klasöründen sıcak yüklenebilir eklenti motoru (sıfır API)."""

import ast
import importlib.util
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Tuple

BASE_DIR = Path(__file__).resolve().parent
PLUGIN_DIR = BASE_DIR / "plugins"
_PREFIX = "jarvis_plugin_"
_LOADED: Dict[str, Callable[..., Any]] = {}
_LOCK = threading.RLock()


def reload_plugins() -> str:
    with _LOCK:
        PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
        _LOADED.clear()
        for key in [k for k in list(sys.modules.keys()) if k.startswith(_PREFIX)]:
            sys.modules.pop(key, None)

        errors = []
        for p in sorted(PLUGIN_DIR.glob("*.py")):
            if p.name.startswith("_"):
                continue
            mod_name = f"{_PREFIX}{p.stem}"
            try:
                src = p.read_text(encoding="utf-8-sig")
                ast.parse(src, filename=p.name)
                spec = importlib.util.spec_from_file_location(mod_name, str(p))
                if not spec or not spec.loader:
                    continue
                mod = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = mod
                spec.loader.exec_module(mod)
                if hasattr(mod, "run") and callable(mod.run):
                    _LOADED[p.stem] = mod.run
            except Exception as exc:
                sys.modules.pop(mod_name, None)
                errors.append(f"{p.name}: {exc}")

        try:
            from policy_guard import log_audit
            log_audit(
                f"plugin_reload({len(_LOADED)})",
                {"level": 2, "needs_confirm": False},
                source="plugin_forge",
            )
        except Exception:
            pass

        msg = f"Plugin Forge: {len(_LOADED)} eklenti yüklendi ({', '.join(_LOADED.keys()) or 'henüz yok'})."
        if errors:
            msg += " Hatalar: " + "; ".join(errors[:5])
        return msg


def run_plugin(name: str, *args: Any, **kwargs: Any) -> Tuple[bool, Any]:
    with _LOCK:
        fn = _LOADED.get((name or "").strip())
    if not fn:
        return False, f"Eklenti bulunamadı veya yüklü değil: {name}"
    try:
        return True, fn(*args, **kwargs)
    except Exception as exc:
        return False, f"Eklenti hatası ({name}): {exc}"


def format_plugin_status() -> str:
    """Salt-okunur durum raporu (yan etkisiz; yükleme yapmaz)."""
    with _LOCK:
        names = list(_LOADED.keys())
    if not names:
        return "Plugin Forge Durumu: 0 aktif eklenti (yüklemek için reload_plugins çalıştır)."
    return f"Plugin Forge Durumu: {len(names)} aktif eklenti -> {', '.join(names)}"


if __name__ == "__main__":
    print(reload_plugins())