# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Yerel Ekran, Fare ve Klavye Otomasyon Ajanı (Win32 ctypes, sıfır API)."""

import ctypes
import time
from typing import Any, Dict, Tuple

user32 = ctypes.windll.user32


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="vision_operator")
    except Exception:
        pass


def get_screen_size() -> Tuple[int, int]:
    return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))


def get_cursor_pos() -> Tuple[int, int]:
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def move_cursor(x: int, y: int) -> Tuple[bool, str]:
    w, h = get_screen_size()
    cx = max(0, min(int(x), w - 1))
    cy = max(0, min(int(y), h - 1))
    user32.SetCursorPos(cx, cy)
    _emit_safe("vision.cursor_moved", {"x": cx, "y": cy})
    return True, f"Fare ({cx}, {cy}) konumuna taşındı."


def click(button: str = "left", x: int = -1, y: int = -1) -> Tuple[bool, str]:
    if x >= 0 and y >= 0:
        move_cursor(x, y)
    btn = (button or "left").strip().lower()
    if btn == "right":
        user32.mouse_event(0x0008, 0, 0, 0, 0)  # RIGHTDOWN
        time.sleep(0.03)
        user32.mouse_event(0x0010, 0, 0, 0, 0)  # RIGHTUP
    else:
        user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
        time.sleep(0.03)
        user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
    pos = get_cursor_pos()
    _emit_safe("vision.clicked", {"button": btn, "x": pos[0], "y": pos[1]})
    return True, f"{btn} tıklama yapıldı: {pos}"


def press_vk(vk_code: int) -> Tuple[bool, str]:
    user32.keybd_event(vk_code, 0, 0, 0)
    time.sleep(0.02)
    user32.keybd_event(vk_code, 0, 0x0002, 0)  # KEYEVENTF_KEYUP
    _emit_safe("vision.key_pressed", {"vk": vk_code})
    return True, f"Tuş gönderildi (VK={vk_code})."


def format_vision_status() -> str:
    w, h = get_screen_size()
    x, y = get_cursor_pos()
    active = ""
    try:
        from context_watcher import get_active_window_title
        active = get_active_window_title()
    except Exception:
        active = "-"
    return (
        "Görsel Otomasyon (Vision Operator) Durumu:\n"
        f"- Ekran çözünürlüğü: {w}x{h}\n"
        f"- Fare konumu: ({x}, {y})\n"
        f"- Aktif pencere: {active or '-'}"
    )


if __name__ == "__main__":
    print(format_vision_status())