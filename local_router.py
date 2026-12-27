# -*- coding: utf-8 -*-
"""İnternetsiz/kota dostu 0 ms yerel komut yönlendirici ve Ollama (gemma3:4b) fallback."""

import json
import urllib.request
from datetime import datetime
from typing import Optional

import settings


def try_local_intent(text: str, suite=None) -> Optional[str]:
    """Basit komutları LLM'e gitmeden 0 ms'de yerel olarak yanıtlar."""
    t = (text or "").strip().lower()
    if not t:
        return None

    if any(k in t for k in ("saat kaç", "saat kac")):
        return f"Saat {datetime.now().strftime('%H:%M')}."

    if "sessiz mod" in t or "sesi kapat" in t:
        settings.set_state("silent_mode", True)
        settings.set_state("voice_enabled", False)
        return "Sessiz mod açıldı."

    if "sesi aç" in t or "sesi ac" in t:
        settings.set_state("silent_mode", False)
        settings.set_state("voice_enabled", True)
        return "Ses açıldı."

    if suite is not None:
        if "pomo başlat" in t or "pomodoro başlat" in t:
            return suite.start_pomodoro(25, "Genel")
        if "pomo durdur" in t or "pomodoro durdur" in t:
            return suite.stop_pomodoro()

    if "gözler mutlu" in t or "gozler mutlu" in t:
        settings.set_state("eye_mood", "mutlu")
        return "Göz ifadesi mutlu yapıldı."

    if "gözler normal" in t or "gozler normal" in t:
        settings.set_state("eye_mood", "normal")
        return "Göz ifadesi normale döndürüldü."

    if any(k in t for k in ("canlı maç", "canli mac", "gs skor", "galatasaray skor")):
        try:
            from sports_live import fetch_gs_live_match
            m = fetch_gs_live_match(force=True)
            if m:
                return f"{m['home']} {m['home_score']}-{m['away_score']} {m['away']} ({m['minute'] or m['status']})"
            return "Şu an canlı Galatasaray maçı görünmüyor."
        except Exception as exc:
            return f"Canlı skor kontrol edilemedi: {exc}"

    return None


def ask_ollama_fallback(prompt: str, model: str = "gemma3:4b", timeout: int = 20) -> Optional[str]:
    """İnternet/API kotası bittiğinde yerel Ollama üzerinden yanıt üretir."""
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data.get("response", "")).strip() or None
    except Exception as exc:
        settings.log_event(f"[LOCAL-ROUTER] Ollama fallback hatası: {exc}")
        return None
