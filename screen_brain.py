# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Screen Brain: Aktif pencere başlığı & panodaki hata/traceback yakalayıcı (sıfır API)."""

import ctypes
import re
from typing import Any, Dict

_ERR_RE = re.compile(r"(Traceback \(most recent call last\)|SyntaxError:|NameError:|TypeError:|ImportError:|ModuleNotFoundError:|AttributeError:|KeyError:|ValueError:)", re.IGNORECASE)


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="screen_brain")
    except Exception:
        pass


def get_active_window_title() -> str:
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return "(pencere yok)"
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return "(başlıksız)"
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return "(okunamadı)"


def get_clipboard_text() -> str:
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        try:
            txt = r.clipboard_get()
        finally:
            r.destroy()
        return str(txt)
    except Exception:
        return ""


def scan_screen_context() -> str:
    title = get_active_window_title()
    clip = get_clipboard_text()
    has_err = bool(clip and _ERR_RE.search(clip))
    if has_err:
        _emit_safe("ekran.hata_yakalandi", {"window": title, "snippet": clip[:240]})
        last_line = [ln.strip() for ln in clip.splitlines() if ln.strip()][-1] if clip.splitlines() else ""
        return (
            f"Screen Brain: Aktif pencere='{title}'\n"
            f"- Panoda Python hatası yakalandı!\n"
            f"- Özet satır: {last_line[:160]}"
        )
    return f"Screen Brain: Aktif pencere='{title}' | Panoda aktif hata izi yok."


if __name__ == "__main__":
    print(scan_screen_context())