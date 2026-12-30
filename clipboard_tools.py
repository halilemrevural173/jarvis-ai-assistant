# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık yerel Windows pano (clipboard) araçları."""

import ctypes
import subprocess
from typing import Tuple


def get_clipboard_text() -> Tuple[bool, str]:
    """Windows panosundaki metni UTF-8 olarak okur."""
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Get-Clipboard -Raw"],
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
        text = out.decode("utf-8", errors="ignore").strip()
        if not text:
            return False, "Pano şu an boş."
        return True, text
    except Exception as exc:
        return False, f"Pano okunamadı: {exc}"


def clear_clipboard() -> Tuple[bool, str]:
    """Windows panosunu temizler."""
    try:
        ctypes.windll.user32.OpenClipboard(0)
        ctypes.windll.user32.EmptyClipboard()
        ctypes.windll.user32.CloseClipboard()
        return True, "Pano temizlendi."
    except Exception as exc:
        return False, f"Pano temizlenemedi: {exc}"


def summarize_clipboard_preview(max_chars: int = 300) -> str:
    """Panodaki metnin kısa bir önizlemesini döndürür."""
    ok, data = get_clipboard_text()
    if not ok:
        return data
    char_len = len(data)
    word_len = len(data.split())
    preview = data if char_len <= max_chars else data[:max_chars].rstrip() + "..."
    return f"Panoda {word_len} kelime ({char_len} karakter) var:\n{preview}"


if __name__ == "__main__":
    print(summarize_clipboard_preview())
