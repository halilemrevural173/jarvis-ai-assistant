# -*- coding: utf-8 -*-
"""Döngüsel importları kırmak için hafif niyet (intent) dağıtıcısı."""

from typing import Callable, Optional

_HANDLER: Optional[Callable[[str], Optional[str]]] = None


def register_intent_handler(handler: Callable[[str], Optional[str]]) -> None:
    """Üst katman yönlendiriciyi (ör. local_router.try_local_intent) kaydeder."""
    global _HANDLER
    _HANDLER = handler


def dispatch_intent(text: str) -> Optional[str]:
    """Kayıtlı yönlendirici varsa komutu iletir; yoksa None döner."""
    if _HANDLER is None:
        return None
    return _HANDLER(text)