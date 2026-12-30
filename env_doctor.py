# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Env Doctor: Python, OS ve opsiyonel paket denetçisi (sıfır API)."""

import importlib.util
import platform
import sys


def run_env_doctor() -> str:
    py_ver = sys.version.split()[0]
    os_info = f"{platform.system()} {platform.release()}"
    pkgs = ["pygame", "PyInstaller", "sqlite3", "tkinter"]
    statuses = []
    for pkg in pkgs:
        ok = importlib.util.find_spec(pkg) is not None
        statuses.append(f"{pkg}:{'OK' if ok else 'YOK'}")

    ver_file = "35.10.0"
    try:
        from pathlib import Path
        vp = Path(__file__).resolve().parent / "VERSION"
        if vp.is_file():
            ver_file = vp.read_text(encoding="utf-8").strip()
    except Exception:
        pass

    return (
        "Env Doctor:\n"
        f"- Sürüm (VERSION): {ver_file}\n"
        f"- Python: {py_ver} | Platform: {os_info}\n"
        f"- Paketler: {', '.join(statuses)}"
    )


if __name__ == "__main__":
    print(run_env_doctor())