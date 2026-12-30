# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Screen Brain: Aktif pencere başlığı & panodaki hata/traceback yakalayıcı (sıfır API)."""

import ctypes
import ctypes.wintypes as wt
import os
import re
import time
from typing import Any, Dict

_ERR_RE = re.compile(
    r"(Traceback \(most recent call last\)|SyntaxError:|NameError:|TypeError:|ImportError:|ModuleNotFoundError:|AttributeError:|KeyError:|ValueError:)",
    re.IGNORECASE,
)
CF_UNICODETEXT = 13


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="screen_brain")
    except Exception:
        pass


def get_active_window_title() -> str:
    if os.name != "nt":
        return "(yalnızca Windows)"
    try:
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.GetForegroundWindow.argtypes = []
        u.GetForegroundWindow.restype = wt.HWND
        u.GetWindowTextLengthW.argtypes = [wt.HWND]
        u.GetWindowTextLengthW.restype = ctypes.c_int
        u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
        u.GetWindowTextW.restype = ctypes.c_int

        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return "(pencere yok)"
        length = u.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return "(başlıksız)"
        buf = ctypes.create_unicode_buffer(length + 1)
        u.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return "(okunamadı)"


def get_clipboard_text() -> str:
    """Thread-safe Win32 ctypes pano okuyucu (Tkinter penceresi açmaz)."""
    if os.name != "nt":
        return ""
    u = ctypes.WinDLL("user32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    u.OpenClipboard.argtypes = [wt.HWND]
    u.OpenClipboard.restype = wt.BOOL
    u.IsClipboardFormatAvailable.argtypes = [wt.UINT]
    u.IsClipboardFormatAvailable.restype = wt.BOOL
    u.GetClipboardData.argtypes = [wt.UINT]
    u.GetClipboardData.restype = wt.HANDLE
    u.CloseClipboard.argtypes = []
    u.CloseClipboard.restype = wt.BOOL
    k.GlobalLock.argtypes = [wt.HANDLE]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalUnlock.argtypes = [wt.HANDLE]
    k.GlobalUnlock.restype = wt.BOOL

    opened = False
    for _ in range(3):
        if u.OpenClipboard(None):
            opened = True
            break
        time.sleep(0.02)
    if not opened:
        return ""
    try:
        if not u.IsClipboardFormatAvailable(CF_UNICODETEXT):
            return ""
        handle = u.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = k.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            k.GlobalUnlock(handle)
    except Exception:
        return ""
    finally:
        u.CloseClipboard()


def scan_screen_context() -> str:
    title = get_active_window_title()
    clip = get_clipboard_text()
    has_err = bool(clip and _ERR_RE.search(clip))
    if has_err:
        _emit_safe("ekran.hata_yakalandi", {"window": title, "snippet": clip[:240]})
        non_empty = [ln.strip() for ln in clip.splitlines() if ln.strip()]
        last_line = non_empty[-1] if non_empty else ""
        return (
            f"Screen Brain: Aktif pencere='{title}'\n"
            f"- Panoda Python hatası yakalandı!\n"
            f"- Özet satır: {last_line[:160]}"
        )
    return f"Screen Brain: Aktif pencere='{title}' | Panoda aktif hata izi yok."


if __name__ == "__main__":
    print(scan_screen_context())