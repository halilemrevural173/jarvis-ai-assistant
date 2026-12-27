# -*- coding: utf-8 -*-
"""Gerçek Zamanlı Streaming Yanıt -> Cümle Bazlı TTS Kuyruğu."""

import queue
import re
import threading
from typing import Callable, Iterable, List, Optional

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_ACTIVE_RUNNERS_LOCK = threading.Lock()
_ACTIVE_RUNNERS: List["StreamingTTSRunner"] = []


def stop_streaming_tts() -> int:
    """Aktif tüm StreamingTTSRunner örneklerini durdurur."""
    with _ACTIVE_RUNNERS_LOCK:
        runners = list(_ACTIVE_RUNNERS)
    for runner in runners:
        try:
            runner.interrupt()
        except Exception:
            pass
    return len(runners)


class SentenceStreamBuffer:
    """Akıştan (token/parça) gelen metni tam cümlelere bölüp anında yayınlar."""

    def __init__(self, min_chars: int = 18):
        self.min_chars = min_chars
        self._buf = ""

    def feed(self, chunk: str) -> List[str]:
        if not chunk:
            return []
        self._buf += chunk
        parts = _SENTENCE_SPLIT_RE.split(self._buf)
        if len(parts) <= 1:
            return []
        ready: List[str] = []
        keep = parts[-1]
        for seg in parts[:-1]:
            s = seg.strip()
            if not s:
                continue
            if len(s) < self.min_chars and ready:
                ready[-1] = f"{ready[-1]} {s}"
            else:
                ready.append(s)
        self._buf = keep
        return ready

    def flush(self) -> List[str]:
        rem = self._buf.strip()
        self._buf = ""
        return [rem] if rem else []


class StreamingTTSRunner:
    """Arka plan iş parçacığında cümleleri sırayla seslendirir (ilk ses gecikmesini düşürür)."""

    def __init__(self, speak_fn: Callable[[str], None], on_text: Optional[Callable[[str], None]] = None):
        self.speak_fn = speak_fn
        self.on_text = on_text
        self._q: "queue.Queue[Optional[str]]" = queue.Queue()
        self._stop = threading.Event()
        self._worker: Optional[threading.Thread] = None

    def _loop(self):
        while not self._stop.is_set():
            try:
                sentence = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            if sentence is None:
                break
            if not self._stop.is_set():
                try:
                    self.speak_fn(sentence)
                except Exception:
                    pass

    def stream_and_speak(self, token_stream: Iterable[str]) -> str:
        buf = SentenceStreamBuffer()
        full_text: List[str] = []
        self._stop.clear()
        self._q = queue.Queue()
        worker = threading.Thread(target=self._loop, daemon=True)
        self._worker = worker
        with _ACTIVE_RUNNERS_LOCK:
            _ACTIVE_RUNNERS.append(self)
        worker.start()
        try:
            for chunk in token_stream:
                if self._stop.is_set():
                    break
                full_text.append(chunk)
                if self.on_text:
                    self.on_text(chunk)
                for sentence in buf.feed(chunk):
                    self._q.put(sentence)
            if not self._stop.is_set():
                for sentence in buf.flush():
                    self._q.put(sentence)
        finally:
            self._q.put(None)
            worker.join(timeout=30)
            with _ACTIVE_RUNNERS_LOCK:
                if self in _ACTIVE_RUNNERS:
                    _ACTIVE_RUNNERS.remove(self)
            self._worker = None
        return "".join(full_text)

    def interrupt(self):
        """Barge-in / araya girme için kuyruğu anında durdurur."""
        self._stop.set()
        while not self._q.empty():
            try:
                self._q.get_nowait()
            except queue.Empty:
                break
