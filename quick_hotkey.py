# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Quick Hotkey: Win32 ctypes global kısayol yöneticisi (Ctrl+Alt+J, sıfır API)."""

import ctypes

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
VK_J = 0x4A
HOTKEY_ID = 173


def test_register_hotkey() -> str:
    """Ctrl+Alt+J kısayolunun sistemde müsait olup olmadığını güvenli şekilde test edip bırakır."""
    try:
        user32 = ctypes.windll.user32
        ok = bool(user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT, VK_J))
        if ok:
            user32.UnregisterHotKey(None, HOTKEY_ID)
            return "Quick Hotkey: 'Ctrl+Alt+J' müsait ve kullanıma hazır."
        return "Quick Hotkey: 'Ctrl+Alt+J' şu an başka bir uygulama tarafından kullanılıyor."
    except Exception as exc:
        return f"Quick Hotkey kontrol hatası: {exc}"


if __name__ == "__main__":
    print(test_register_hotkey())