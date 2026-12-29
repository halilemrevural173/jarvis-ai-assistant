# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Sıfır bağımlılık yerel Windows pencere yönetimi."""

import ctypes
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


def _hotkey(vk1: int, vk2: int) -> None:
    u = ctypes.windll.user32
    u.keybd_event(vk1, 0, 0, 0)
    u.keybd_event(vk2, 0, 0, 0)
    u.keybd_event(vk2, 0, KEYEVENTF_KEYUP, 0)
    u.keybd_event(vk1, 0, KEYEVENTF_KEYUP, 0)


def window_action(action: str) -> Tuple[bool, str]:
    """Aktif pencere veya masaüstü üzerinde işlem yapar."""
    u = ctypes.windll.user32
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
        u.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        return True, "Aktif pencereye kapatma komutu gönderildi."

    return False, f"Bilinmeyen pencere komutu: {action}"


if __name__ == "__main__":
    print("[OK] window_ctrl.py hazir (masaustu, kucult, buyut, kapat, alt_tab).")
