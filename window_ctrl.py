# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık yerel Windows pencere yönetimi."""

import ctypes
import ctypes.wintypes as wt
import os
from typing import Tuple

SW_MINIMIZE = 6
SW_MAXIMIZE = 3
SW_RESTORE = 9
WM_CLOSE = 0x0010

VK_LWIN = 0x5B
VK_D = 0x44
VK_MENU = 0x12
VK_TAB = 0x09
KEYEVENTF_KEYUP = 0x0002

_PROTECTED_CLASSES = {"progman", "workerw", "shell_traywnd", "shell_secondarytraywnd"}


def _get_user32():
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.GetForegroundWindow.argtypes = []
    u.GetForegroundWindow.restype = wt.HWND
    u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    u.ShowWindow.restype = wt.BOOL
    u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    u.PostMessageW.restype = wt.BOOL
    u.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    u.GetClassNameW.restype = ctypes.c_int
    u.keybd_event.argtypes = [wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_size_t]
    u.keybd_event.restype = None
    return u


def _hotkey(vk1: int, vk2: int) -> None:
    u = _get_user32()
    u.keybd_event(vk1, 0, 0, 0)
    try:
        u.keybd_event(vk2, 0, 0, 0)
    finally:
        u.keybd_event(vk2, 0, KEYEVENTF_KEYUP, 0)
        u.keybd_event(vk1, 0, KEYEVENTF_KEYUP, 0)


def _window_class(u, hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(128)
    n = u.GetClassNameW(hwnd, buf, 128)
    return buf.value.strip().lower() if n > 0 else ""


def window_action(action: str) -> Tuple[bool, str]:
    """Aktif pencere veya masaüstü üzerinde güvenli işlem yapar."""
    if os.name != "nt":
        return False, "Pencere kontrolü yalnızca Windows'ta desteklenir."
    u = _get_user32()
    a = (action or "").strip().lower()

    if a in ("desktop", "masaustu", "masaüstü"):
        _hotkey(VK_LWIN, VK_D)
        return True, "Masaüstü gösterildi / pencereler geri getirildi."

    if a in ("alt_tab", "degistir", "pencere_degistir"):
        _hotkey(VK_MENU, VK_TAB)
        return True, "Sonraki pencereye geçildi."

    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return False, "Aktif bir pencere bulunamadı."

    if a in ("minimize", "kucult", "küçült"):
        u.ShowWindow(hwnd, SW_MINIMIZE)
        return True, "Aktif pencere küçültüldü."

    if a in ("maximize", "buyut", "büyüt", "tam_ekran"):
        u.ShowWindow(hwnd, SW_MAXIMIZE)
        return True, "Aktif pencere büyütüldü."

    if a in ("restore", "eski_hal"):
        u.ShowWindow(hwnd, SW_RESTORE)
        return True, "Pencere eski boyutuna döndürüldü."

    if a in ("close", "kapat"):
        cls_name = _window_class(u, hwnd)
        if cls_name in _PROTECTED_CLASSES:
            return False, f"Masaüstü/görev çubuğu penceresi ({cls_name}) güvenlik nedeniyle kapatılmadı."
        u.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        return True, "Aktif pencereye kapatma komutu gönderildi."

    return False, f"Bilinmeyen pencere komutu: {action}"


if __name__ == "__main__":
    print("[OK] window_ctrl.py hazir (masaustu, kucult, buyut, kapat, alt_tab).")