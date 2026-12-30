# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Otomatik Ekran & Uygulama Farkındalığı + Odak Modu Bekçisi."""

import ctypes
import threading
import time
from typing import Dict, List, Tuple

_FOCUS_MODE = False
_FOCUS_LOCK = threading.Lock()
_WATCH_THREAD = None
_STOP_EVENT = threading.Event()
_LAST_ALERT_TS = 0.0

DISTRACTION_KEYWORDS: List[str] = [
    "youtube", "netflix", "twitch", "instagram", "tiktok", "twitter", "x.com",
    "reddit", "discord", "steam", "epic games", "oyun", "game",
]

STUDY_KEYWORDS: List[str] = [
    "vs code", "visual studio", "pycharm", "powershell", "terminal",
    "cmd", "pdf", "freenotes", "notion", "obsidian", "word", "excel", "not defteri",
]


def get_active_window_title() -> str:
    """Windows API ile aktif pencerenin başlığını döndürür."""
    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return ""
    length = u.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    u.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value.strip()


def classify_activity(title: str) -> str:
    low = (title or "").lower()
    if not low:
        return "boşta"
    if any(k in low for k in DISTRACTION_KEYWORDS):
        return "dikkat dağıtıcı / eğlence"
    if any(k in low for k in STUDY_KEYWORDS):
        return "çalışma / geliştirme"
    return "genel kullanım"


def get_current_context() -> Dict[str, str]:
    title = get_active_window_title()
    return {
        "title": title or "(Başlık yok)",
        "category": classify_activity(title),
        "focus_mode": "açık" if is_focus_mode() else "kapalı",
    }


def is_focus_mode() -> bool:
    with _FOCUS_LOCK:
        return _FOCUS_MODE


def _focus_loop(interval_sec: float = 4.0, cooldown_sec: float = 60.0) -> None:
    global _LAST_ALERT_TS
    while not _STOP_EVENT.is_set():
        if is_focus_mode():
            title = get_active_window_title()
            cat = classify_activity(title)
            now = time.time()
            if cat == "dikkat dağıtıcı / eğlence" and (now - _LAST_ALERT_TS) >= cooldown_sec:
                _LAST_ALERT_TS = now
                try:
                    ctypes.windll.user32.MessageBoxW(
                        0,
                        f"Odak modu aktifken dikkat dağıtıcı pencere tespit edildi:\n{title}",
                        "Jarvis Odak Bekçisi",
                        0x00040030,  # MB_ICONWARNING | MB_TOPMOST
                    )
                except Exception:
                    pass
        _STOP_EVENT.wait(interval_sec)


def set_focus_mode(enabled: bool) -> Tuple[bool, str]:
    global _FOCUS_MODE, _WATCH_THREAD
    with _FOCUS_LOCK:
        _FOCUS_MODE = bool(enabled)
    if enabled:
        _STOP_EVENT.clear()
        if _WATCH_THREAD is None or not _WATCH_THREAD.is_alive():
            _WATCH_THREAD = threading.Thread(target=_focus_loop, daemon=True)
            _WATCH_THREAD.start()
        return True, "Odak modu açıldı. Dikkat dağıtıcı pencereler izleniyor."
    return True, "Odak modu kapatıldı."


def format_context_report() -> str:
    ctx = get_current_context()
    return (
        f"Anlık Bağlam:\n"
        f"- Aktif pencere: {ctx['title']}\n"
        f"- Kategori: {ctx['category']}\n"
        f"- Odak modu: {ctx['focus_mode']}"
    )


if __name__ == "__main__":
    print(format_context_report())
