# -*- coding: utf-8 -*-
"""Yerel el hareketi (Gesture) kontrol modülü.

Görüntüler hiçbir dış sunucuya gönderilmez ve diske kaydedilmez.
"""

import ctypes
import os
import threading
import time
from typing import Optional

try:
    import cv2
    HAS_CV2 = True
except Exception:
    cv2 = None
    HAS_CV2 = False

try:
    import mediapipe as mp
    HAS_MP = True
except Exception:
    mp = None
    HAS_MP = False

from settings import get_state, log_event

_stop_evt = threading.Event()
_thread: Optional[threading.Thread] = None


def _win_scroll(delta: int) -> None:
    """Ek paket olmadan Windows fare tekerleği kaydırma."""
    if os.name == "nt":
        ctypes.windll.user32.mouse_event(0x0800, 0, 0, int(delta), 0)


def _toggle_play_pause() -> None:
    try:
        from services import send_media_key
        send_media_key("play_pause")
    except Exception as exc:
        log_event(f"[GESTURE] Medya tuşu hatası: {exc}")


def _count_extended_fingers(lm) -> int:
    """21 eklem noktasından açık parmak sayısını (0-5) döndürür."""
    tips = (8, 12, 16, 20)
    pips = (6, 10, 14, 18)
    extended = 0
    for tip, pip in zip(tips, pips):
        if lm[tip].y < lm[pip].y:
            extended += 1
    # Başparmak yatay mesafe kontrolü
    if abs(lm[4].x - lm[2].x) > 0.04:
        extended += 1
    return extended


def _loop() -> None:
    if not (HAS_CV2 and HAS_MP):
        log_event("[GESTURE] Eksik paket: pip install opencv-python mediapipe")
        return

    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    cap = None
    last_action = 0.0
    prev_scroll_y: Optional[float] = None

    try:
        while not _stop_evt.is_set():
            enabled = bool(get_state("hand_tracking_enabled"))
            if not enabled:
                if cap is not None:
                    cap.release()
                    cap = None
                prev_scroll_y = None
                time.sleep(0.5)
                continue

            if cap is None:
                cap = cv2.VideoCapture(0)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                if not cap.isOpened():
                    log_event("[GESTURE] Kamera açılamadı.")
                    cap.release()
                    cap = None
                    time.sleep(2.0)
                    continue

            ok, frame = cap.read()
            if not ok:
                time.sleep(0.1)
                continue

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = hands.process(rgb)
            now = time.monotonic()

            if res.multi_hand_landmarks:
                lm = res.multi_hand_landmarks[0].landmark
                fingers = _count_extended_fingers(lm)

                # 5 parmak açık -> Oynat/Duraklat (1.0 sn bekleme süresi)
                if fingers == 5 and (now - last_action) > 1.0:
                    _toggle_play_pause()
                    last_action = now
                    prev_scroll_y = None
                # Sadece işaret parmağı açık -> Parmak ucu hareketiyle PDF/sayfa kaydır
                elif (
                    lm[8].y < lm[6].y
                    and lm[12].y > lm[10].y
                    and lm[16].y > lm[14].y
                    and lm[20].y > lm[18].y
                ):
                    cur_y = lm[8].y
                    if prev_scroll_y is not None:
                        dy = cur_y - prev_scroll_y
                        if abs(dy) > 0.015:
                            _win_scroll(-120 if dy > 0 else 120)
                            prev_scroll_y = cur_y
                    else:
                        prev_scroll_y = cur_y
                else:
                    prev_scroll_y = None
            else:
                prev_scroll_y = None

            time.sleep(0.02)
    finally:
        if cap is not None:
            cap.release()
        hands.close()


def start_hand_gesture_loop() -> bool:
    global _thread
    if _thread is not None and _thread.is_alive():
        return True
    _stop_evt.clear()
    _thread = threading.Thread(target=_loop, daemon=True, name="hand-gesture")
    _thread.start()
    return True


def stop_hand_gesture_loop() -> None:
    _stop_evt.set()
