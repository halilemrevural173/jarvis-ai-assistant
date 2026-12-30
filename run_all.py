# -*- coding: utf-8 -*-
"""
Robot Core v35.10 — Birleşik Başlatıcı (Launcher)
Aynı klasördeki modülleri tek noktadan yönetir, bağımlılıkları kontrol eder,
isteğe bağlı --self-test / --oled-only modlarını çalıştırır ve main.py'yi başlatır.
"""

import os
import sys
import socket
import argparse
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

CORE_MODULES = [
    "settings",
    "security",
    "memory",
    "rag",
    "ai_router",
    "audio",
    "plugins_mgr",
    "body_bridge",
    "live_mgr",
    "services",
    "commands",
    "oled_worker",
    "web_server",
    "desktop_ui",
    "hand_gesture",
]


def check_modules() -> tuple[list[str], list[str]]:
    present = []
    missing = []
    for mod in CORE_MODULES:
        py_path = BASE_DIR / f"{mod}.py"
        if py_path.exists():
            present.append(mod)
        else:
            missing.append(mod)
    return present, missing


def is_port_open(host: str, port: int, timeout: float = 0.5, udp: bool = False) -> bool:
    if udp:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.bind((host, port))
            return False
        except OSError:
            return True
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def run_cmd(args: list[str], cwd: Path = BASE_DIR) -> int:
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env["PYTHONUNBUFFERED"] = "1"
    if getattr(sys, "frozen", False):
        import runpy
        sys.argv = list(args)
        try:
            runpy.run_path(str(cwd / args[0]), run_name="__main__")
            return 0
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 0
    proc = subprocess.run([sys.executable, "-u", *args], cwd=str(cwd), env=env)
    return proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Robot Core v35.10 Birleşik Başlatıcı")
    parser.add_argument("--check", action="store_true", help="Modül ve port durumunu kontrol et")
    parser.add_argument("--self-test", action="store_true", help="main.py --self-test çalıştır")
    parser.add_argument("--oled-only", action="store_true", help="Sadece OLED işçisini başlat")
    parser.add_argument("--no-reload-check", action="store_true", help="Ön kontrolü atla")
    parser.add_argument("extra_args", nargs=argparse.REMAINDER, help="main.py'ye iletilecek ek argümanlar")
    args = parser.parse_args()

    present, missing = check_modules()

    if args.check:
        print(f"Klasör: {BASE_DIR}")
        print(f"Bulunan modüller ({len(present)}/{len(CORE_MODULES)}): {', '.join(present)}")
        if missing:
            print(f"Eksik modüller: {', '.join(missing)}")
        for name, port, is_udp in [("WebSocket (ESP32)", 8765, False), ("HTTP/PWA", 8766, False), ("OLED UDP", 8769, True)]:
            status = "AÇIK/KULLANIMDA" if is_port_open("127.0.0.1", port, udp=is_udp) else "BOŞ"
            print(f" - {name} [{port}]: {status}")
        return 0 if not missing else 1

    if not args.no_reload_check and missing:
        print(f"Uyarı: Eksik modüller tespit edildi: {', '.join(missing)}")

    if args.self_test:
        return run_cmd(["main.py", "--self-test"])

    if args.oled_only:
        return run_cmd(["oled_worker.py", "--worker", "8769"])

    main_py = BASE_DIR / "main.py"
    if not main_py.exists():
        print("Hata: main.py bulunamadı.")
        return 1

    forward_args = ["main.py"] + [a for a in args.extra_args if a != "--"]
    return run_cmd(forward_args)


if __name__ == "__main__":
    raise SystemExit(main())
