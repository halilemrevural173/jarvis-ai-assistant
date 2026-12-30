# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır bağımlılık yerel geri sayım sayacı ve hatırlatıcı."""

import ctypes
import re
import threading
import time
import winsound
from typing import Dict, List, Tuple

_ACTIVE_TIMERS: List[Dict] = []
_LOCK = threading.Lock()


def _notify(title: str, message: str) -> None:
    try:
        for _ in range(3):
            winsound.Beep(880, 220)
            time.sleep(0.1)
    except Exception:
        pass
    try:
        # MB_OK (0) | MB_ICONINFORMATION (0x40) | MB_TOPMOST (0x40000)
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x00040040)
    except Exception:
        pass


def start_timer(seconds: int, label: str = "Sayaç") -> Tuple[bool, str]:
    """Arka planda çalışan bir geri sayım sayacı başlatır."""
    if seconds <= 0:
        return False, "Süre sıfırdan büyük olmalı."

    end_ts = time.time() + seconds

    def _done():
        with _LOCK:
            _ACTIVE_TIMERS[:] = [t for t in _ACTIVE_TIMERS if t["end_ts"] != end_ts or t["label"] != label]
        _notify("Jarvis Hatırlatıcı", f"Süre doldu: {label}")

    th = threading.Timer(seconds, _done)
    th.daemon = True
    th.start()

    with _LOCK:
        _ACTIVE_TIMERS.append({"label": label, "end_ts": end_ts, "timer": th})

    if seconds >= 60:
        mins, rem = divmod(seconds, 60)
        dur = f"{mins} dk {rem} sn" if rem else f"{mins} dakika"
    else:
        dur = f"{seconds} saniye"
    return True, f"'{label}' için {dur} sayaç başlatıldı."


def list_timers() -> str:
    """Aktif sayaçları listeler."""
    now = time.time()
    with _LOCK:
        alive = [t for t in _ACTIVE_TIMERS if t["end_ts"] > now]
        _ACTIVE_TIMERS[:] = alive
    if not alive:
        return "Şu an çalışan aktif bir sayaç yok."
    lines = ["Aktif Sayaçlar:"]
    for t in alive:
        rem = max(0, int(t["end_ts"] - now))
        m, s = divmod(rem, 60)
        lines.append(f"- {t['label']}: {m} dk {s} sn kaldı")
    return "\n".join(lines)


def parse_and_start(text: str) -> Tuple[bool, str]:
    """Doğal Türkçe metinden süre ve etiket çıkarıp sayaç başlatır."""
    low = (text or "").lower()
    m = re.search(r"(\d+)\s*(saniye|sn|dakika|dk|saat)", low)
    if not m:
        return False, "Süre anlaşılamadı (örnek: '10 dakika sonra hatırlat')."
    val = int(m.group(1))
    unit = m.group(2)
    if unit in ("saat",):
        seconds = val * 3600
    elif unit in ("dakika", "dk"):
        seconds = val * 60
    else:
        seconds = val

    label = "Hatırlatıcı"
    after = low[m.end():].strip()
    for prefix in ("sonra bana hatırlat", "sonra hatırlat", "sonra bana hatirlat", "sonra hatirlat", "sayaç", "sayac", "başlat", "baslat"):
        after = after.replace(prefix, "").strip()
    if after:
        label = after.capitalize()
    return start_timer(seconds, label)


if __name__ == "__main__":
    print("[OK] timer_reminder.py hazir (geri sayim ve sesli hatirlatici).")
