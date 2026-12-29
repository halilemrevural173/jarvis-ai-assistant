# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Net Watchdog: İnternet ve yerel port izleyici (sıfır API)."""

import socket
from typing import Dict, List


def _check_tcp(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def check_network() -> Dict[str, bool]:
    status = {
        "internet": _check_tcp("1.1.1.1", 53, timeout=0.8),
        "hud_8770": _check_tcp("127.0.0.1", 8770, timeout=0.4),
        "ollama_11434": _check_tcp("127.0.0.1", 11434, timeout=0.4),
    }
    try:
        from event_bus import emit
        emit("net.status", payload=status, source="net_watchdog")
    except Exception:
        pass
    return status


def format_net_status() -> str:
    st = check_network()
    lines: List[str] = [
        "Net Watchdog (Bağlantı & Port Durumu):",
        f"- İnternet (1.1.1.1:53): {'AÇIK' if st['internet'] else 'KAPALI'}",
        f"- Kokpit HUD (127.0.0.1:8770): {'AÇIK' if st['hud_8770'] else 'KAPALI'}",
        f"- Ollama (127.0.0.1:11434): {'AÇIK' if st['ollama_11434'] else 'KAPALI'}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_net_status())