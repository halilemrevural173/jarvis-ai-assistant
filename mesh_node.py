# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Dağıtık Beyin (Mesh Node): PC + Telefon + ESP32 LAN/UDP Ağ Köprüsü."""

import datetime
import json
import socket
from typing import Any, Dict, List

DEFAULT_PORTS = {
    "ws_esp32": 8765,
    "http_pwa": 8766,
    "oled_udp": 8769,
}


def get_local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        sock.close()


def check_port(port: int, host: str = "127.0.0.1", timeout: float = 0.25) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        return sock.connect_ex((host, int(port))) == 0
    except Exception:
        return False
    finally:
        sock.close()


def broadcast_udp(topic: str, payload: Dict[str, Any], port: int = 8769) -> bool:
    packet = json.dumps(
        {
            "proto": "jarvis-mesh-v1",
            "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ip": get_local_ip(),
            "topic": topic,
            "payload": payload,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(packet, ("255.255.255.255", int(port)))
        return True
    except Exception:
        return False
    finally:
        sock.close()


def format_mesh_status() -> str:
    ip = get_local_ip()
    lines: List[str] = [
        "Dağıtık Ağ (Mesh Node) Durumu:",
        f"- Yerel IP: {ip}",
        "- Düğüm / Port Durumları:",
    ]
    for name, port in DEFAULT_PORTS.items():
        open_flag = check_port(port)
        state = "AÇIK (dinleniyor)" if open_flag else "boş / kapalı"
        lines.append(f"  * {name} (:{port}) -> {state}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_mesh_status())