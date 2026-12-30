# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Clean Exit: Kapanışta hyper_loop ve PID kilidini temiz kapatan kanca."""

import atexit
import signal

_REGISTERED = False


def shutdown_gracefully() -> None:
    try:
        from hyper_loop import stop_loop
        stop_loop()
    except Exception:
        pass
    try:
        from single_instance import release_lock
        release_lock()
    except Exception:
        pass


def register_handlers() -> str:
    global _REGISTERED
    if _REGISTERED:
        return "Clean Exit kancaları zaten kayıtlı."
    atexit.register(shutdown_gracefully)
    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, lambda s, f: (shutdown_gracefully(), exit(0)))
            except Exception:
                pass
    _REGISTERED = True
    return "Clean Exit kancaları (atexit + SIGINT/SIGTERM) kaydedildi."


if __name__ == "__main__":
    print(register_handlers())