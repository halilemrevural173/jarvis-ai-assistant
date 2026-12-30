# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık yerel ağ, IP, Wi-Fi ve ping araçları."""

import re
import socket
import subprocess
from typing import Dict


def get_local_ip() -> str:
    """Bilgisayarın yerel ağ (LAN) IP adresini döndürür."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "Bilinmiyor"


def get_wifi_ssid() -> str:
    """Bağlı olunan Wi-Fi ağının adını (SSID) döndürür."""
    try:
        out = subprocess.check_output(
            ["netsh", "wlan", "show", "interfaces"],
            stderr=subprocess.DEVNULL,
            timeout=3,
        ).decode("utf-8", errors="ignore")
        m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, flags=re.MULTILINE)
        if m:
            return m.group(1).strip()
        return "Wi-Fi bağlı değil (veya Ethernet)"
    except Exception:
        return "Okunamadı"


def check_internet_ping(host: str = "1.1.1.1") -> str:
    """Tek paketlik ping ile internet bağlantısını ve gecikmeyi ölçer."""
    try:
        out = subprocess.check_output(
            ["ping", "-n", "1", "-w", "1500", host],
            stderr=subprocess.DEVNULL,
            timeout=3,
        ).decode("utf-8", errors="ignore")
        m = re.search(r"(\d+)\s*ms", out, flags=re.IGNORECASE)
        if m:
            return f"Bağlı ({m.group(1)} ms)"
        return "Bağlı"
    except Exception:
        return "Bağlantı yok / Zaman aşımı"


def format_network_report() -> str:
    """Ağ durumunu kısa ve okunaklı bir rapor olarak döndürür."""
    info: Dict[str, str] = {
        "İnternet": check_internet_ping(),
        "Yerel IP": get_local_ip(),
        "Wi-Fi": get_wifi_ssid(),
    }
    return "Ağ Durumu:\n" + "\n".join(f"- {k}: {v}" for k, v in info.items())


if __name__ == "__main__":
    print(format_network_report())
