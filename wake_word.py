# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır API yerel sesli uyandırma (wake word) ve dinleme kancası."""

import threading
import time
import winsound
from typing import Callable, List, Optional, Tuple

WAKE_WORDS: List[str] = ["jarvis", "hey jarvis", "merhaba jarvis", "asistan"]

_LISTENING = False
_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_THREAD: Optional[threading.Thread] = None
_ON_COMMAND: Optional[Callable[[str], None]] = None


def check_audio_backend() -> Tuple[bool, str]:
    """Mikrofon / SpeechRecognition altyapısının hazır olup olmadığını kontrol eder."""
    try:
        import speech_recognition as sr  # noqa: F401
    except Exception:
        return False, "SpeechRecognition modülü kurulu değil (pasif mod). İstersen: pip install SpeechRecognition pyaudio"
    try:
        import pyaudio  # noqa: F401
    except Exception:
        return False, "PyAudio kurulu değil (mikrofon erişimi için gerekli)."
    return True, "Sesli uyandırma altyapısı hazır."


def is_wake_listening() -> bool:
    with _LOCK:
        return _LISTENING


def _extract_command_after_wake(text: str) -> Optional[str]:
    low = (text or "").strip().lower()
    for w in WAKE_WORDS:
        idx = low.find(w)
        if idx != -1:
            after = low[idx + len(w):].strip(" ,.:;!?")
            return after if after else ""
    return None


def _dispatch_command(cmd: str) -> None:
    if not cmd:
        try:
            winsound.Beep(1046, 160)
        except Exception:
            pass
        return
    if callable(_ON_COMMAND):
        try:
            _ON_COMMAND(cmd)
        except Exception:
            pass
        return
    try:
        from intent_bus import dispatch_intent as try_local_intent
        res = try_local_intent(cmd)
        if res:
            print(f"[WAKE-WORD] Komut: {cmd}\n[YANIT] {res}")
    except Exception as exc:
        print(f"[WAKE-WORD] Yönlendirme hatası: {exc}")


def _listen_loop() -> None:
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    recognizer.energy_threshold = 300
    recognizer.dynamic_energy_threshold = True

    try:
        mic = sr.Microphone()
    except Exception as exc:
        print(f"[WAKE-WORD] Mikrofon açılamadı: {exc}")
        set_wake_mode(False)
        return

    with mic as source:
        try:
            recognizer.adjust_for_ambient_noise(source, duration=0.8)
        except Exception:
            pass
        while not _STOP_EVENT.is_set():
            try:
                audio = recognizer.listen(source, timeout=1.5, phrase_time_limit=6.0)
                text = recognizer.recognize_google(audio, language="tr-TR")
                cmd = _extract_command_after_wake(text)
                if cmd is not None:
                    _dispatch_command(cmd)
            except Exception:
                continue
            time.sleep(0.05)


def set_wake_mode(enabled: bool, on_command: Optional[Callable[[str], None]] = None) -> Tuple[bool, str]:
    global _LISTENING, _THREAD, _ON_COMMAND
    if enabled:
        ok, msg = check_audio_backend()
        if not ok:
            return False, msg
        if on_command is not None:
            _ON_COMMAND = on_command
        with _LOCK:
            _LISTENING = True
        _STOP_EVENT.clear()
        if _THREAD is None or not _THREAD.is_alive():
            _THREAD = threading.Thread(target=_listen_loop, daemon=True)
            _THREAD.start()
        return True, "Sesli uyandırma açıldı ('Jarvis ...' diyerek komut verebilirsin)."

    with _LOCK:
        _LISTENING = False
    _STOP_EVENT.set()
    return True, "Sesli uyandırma kapatıldı."


def format_wake_status() -> str:
    ok, msg = check_audio_backend()
    state = "açık" if is_wake_listening() else "kapalı"
    return f"Sesli Uyandırma Durumu:\n- Dinleme: {state}\n- Altyapı: {msg}"


if __name__ == "__main__":
    print(format_wake_status())
