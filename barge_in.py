# -*- coding: utf-8 -*-
"""Asistan konuşurken anında susturma (Barge-in) koordinatörü."""

import threading
from typing import Callable, List


class BargeInController:
    """Aktif ses/TTS durdurma geri çağrılarını tek noktadan yönetir."""

    def __init__(self, energy_threshold: float = 0.08):
        self.energy_threshold = energy_threshold
        self._lock = threading.Lock()
        self._speaking = False
        self._stop_hooks: List[Callable[[], None]] = []

    def register_stop_hook(self, fn: Callable[[], None]) -> None:
        with self._lock:
            self._stop_hooks.append(fn)

    def set_speaking(self, active: bool) -> None:
        with self._lock:
            self._speaking = bool(active)

    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return self._speaking

    def check_audio_level(self, normalized_level: float) -> bool:
        """Mikrofon seviyesi eşiği aşarsa ve asistan konuşuyorsa anında keser."""
        if self.is_speaking and normalized_level >= self.energy_threshold:
            self.trigger_interrupt()
            return True
        return False

    def trigger_interrupt(self) -> int:
        """Kayıtlı tüm durdurma fonksiyonlarını çalıştırır."""
        with self._lock:
            self._speaking = False
            hooks = list(self._stop_hooks)
        called = 0
        for fn in hooks:
            try:
                fn()
                called += 1
            except Exception:
                pass
        return called
