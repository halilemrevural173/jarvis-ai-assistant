# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Sıfır API yerel Windows medya kontrolü (Spotify, YouTube vb.)."""

import ctypes
from typing import Tuple

# Windows Virtual-Key Codes (Medya Tuşları)
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3

KEYEVENTF_KEYUP = 0x0002


def _press_vk(vk_code: int, times: int = 1) -> None:
    user32 = ctypes.windll.user32
    for _ in range(max(1, times)):
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)


def media_action(action: str) -> Tuple[bool, str]:
    """Basit medya aksiyonu uygular."""
    a = (action or "").strip().lower()
    if a in ("play_pause", "durdur", "oynat", "devam", "duraklat"):
        _press_vk(VK_MEDIA_PLAY_PAUSE)
        return True, "Medya oynat/duraklat tuşuna basıldı."
    if a in ("next", "sonraki", "gec", "geç", "atla"):
        _press_vk(VK_MEDIA_NEXT_TRACK)
        return True, "Sonraki parçaya geçildi."
    if a in ("prev", "onceki", "önceki", "geri"):
        _press_vk(VK_MEDIA_PREV_TRACK)
        return True, "Önceki parçaya dönüldü."
    if a in ("stop", "kapat"):
        _press_vk(VK_MEDIA_STOP)
        return True, "Medya durduruldu."
    if a in ("mute", "sessiz"):
        _press_vk(VK_VOLUME_MUTE)
        return True, "Ses sessize alındı / açıldı."
    if a in ("vol_up", "ses_ac"):
        _press_vk(VK_VOLUME_UP, times=3)
        return True, "Ses yükseltildi."
    if a in ("vol_down", "ses_kis"):
        _press_vk(VK_VOLUME_DOWN, times=3)
        return True, "Ses kısıldı."
    return False, f"Bilinmeyen medya komutu: {action}"


if __name__ == "__main__":
    print("[OK] media_ctrl.py hazir (Windows medya tuslari aktif).")
