# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Net Watchdog: İnternet ve yerel port izleyici (sıfır API)."""

import socket
from typing import Dict, List, Tuple


def _check_tcp(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _get_jarvis_ports() -> Tuple[int, int]:
    http_port, ws_port = 8766, 8765
    try:
        import settings
        http_port = int(getattr(settings, "HTTP_PORT", 8766))
        ws_port = int(getattr(settings, "WS_PORT", 8765))
    except Exception:
        pass
    return http_port, ws_port


def _check_internet() -> bool:
    for host, port in (("1.1.1.1", 53), ("8.8.8.8", 53), ("1.1.1.1", 443)):
        if _check_tcp(host, port, timeout=0.6):
            return True
    return False


def check_network() -> Dict[str, bool]:
    http_port, ws_port = _get_jarvis_ports()
    status = {
        "internet": _check_internet(),
        "http_web": _check_tcp("127.0.0.1", http_port, timeout=0.4),
        "ws_esp32": _check_tcp("127.0.0.1", ws_port, timeout=0.4),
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
    http_port, ws_port = _get_jarvis_ports()
    st = check_network()
    lines: List[str] = [
        "Net Watchdog (Bağlantı & Port Durumu):",
        f"- İnternet (1.1.1.1/8.8.8.8): {'AÇIK' if st['internet'] else 'KAPALI'}",
        f"- Web/PWA Panel (127.0.0.1:{http_port}): {'AÇIK' if st['http_web'] else 'KAPALI'}",
        f"- ESP32 WS Köprüsü (127.0.0.1:{ws_port}): {'AÇIK' if st['ws_esp32'] else 'KAPALI'}",
        f"- Kokpit HUD (127.0.0.1:8770): {'AÇIK' if st['hud_8770'] else 'KAPALI'}",
        f"- Ollama (127.0.0.1:11434): {'AÇIK' if st['ollama_11434'] else 'KAPALI'}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_net_status())