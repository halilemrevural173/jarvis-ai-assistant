# -*- coding: utf-8 -*-
"""Tek tıkla çalıştırılabilir Jarvis.exe oluşturucu (PyInstaller)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENTRY = ROOT / "main.py"
EXE_NAME = "Jarvis"
BUILD_WORK = Path(os.environ.get("JARVIS_BUILD_DIR", str(ROOT / "_build_exe")))
EXE_OUT_PATH = Path(os.environ.get("JARVIS_EXE_OUT", str(ROOT / f"{EXE_NAME}.exe")))
DIST_DIR = BUILD_WORK / "dist"
WORK_DIR = BUILD_WORK / "work"
SPEC_DIR = BUILD_WORK / "spec"

# Paket içi gerekli kaynaklar (web arayüzü + örnek eklenti yok, plugins/ exe yanında dinamik yüklenir)
ADD_DATA = [
    (str(ROOT / "web"), "web"),
]

# Dinamik import edilen yerel modüller
HIDDEN_IMPORTS = [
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
    "desktop_ui_web",
    "barge_in",
    "esp32_protocol",
    "gemini_tts",
    "hand_gesture",
    "local_router",
    "memory_compact",
    "memory_tidy",
    "news_module",
    "observability",
    "proactive_rules",
    "reflex_engine",
    "self_diag",
    "self_heal",
    "snapshot_mgr",
    "sports_live",
    "streaming_tts",
    "tool_schema",
    "vision_capture",
    "voice_context",
    "webview",
    "edge_tts",
    "pystray",
    "PIL",
    "PIL.ImageGrab",
    "pypdf",
    "websockets",
]


def main() -> int:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        f"--name={EXE_NAME}",
        f"--distpath={DIST_DIR}",
        f"--workpath={WORK_DIR}",
        f"--specpath={SPEC_DIR}",
        f"--paths={ROOT}",
    ]
    for src, dest in ADD_DATA:
        cmd.append(f"--add-data={src}{os.pathsep}{dest}")
    for mod in HIDDEN_IMPORTS:
        cmd.append(f"--hidden-import={mod}")
    cmd.append(str(ENTRY))

    print("PyInstaller çalıştırılıyor...")
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        print(f"Derleme başarısız (exit {res.returncode}).")
        return res.returncode

    built_exe = DIST_DIR / f"{EXE_NAME}.exe"
    target_exe = EXE_OUT_PATH
    if not built_exe.is_file():
        print(f"Hata: {built_exe} bulunamadı.")
        return 1

    target_exe.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(built_exe, target_exe)
    size_mb = target_exe.stat().st_size / (1024 * 1024)
    print(f"[OK] Tek tıkla çalıştırılabilir exe hazır: {target_exe} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
