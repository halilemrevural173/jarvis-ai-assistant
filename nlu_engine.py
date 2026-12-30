# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Sıfır API yerel Türkçe NLU (Niyet & Parametre Çıkarıcı)."""

import re
from typing import Any, Dict, Optional, Tuple


def parse_intent(text: str) -> Optional[Dict[str, Any]]:
    """Doğal Türkçe cümleden niyet (intent) ve parametre (slots) çıkarır."""
    low = (text or "").strip().lower()
    if not low:
        return None

    # Süre çıkarma (dakika / dk / saniye / sn / saat)
    m_time = re.search(r"(\d+)\s*(saniye|sn|dakika|dk|dakikalığına|dakikaligina|saat)", low)
    seconds = None
    if m_time:
        val = int(m_time.group(1))
        unit = m_time.group(2)
        if "saat" in unit:
            seconds = val * 3600
        elif "sn" in unit or "saniye" in unit:
            seconds = val
        else:
            seconds = val * 60

    # 1) Çalışma / ders / odak + isteğe bağlı süre
    if any(k in low for k in ("ders çalış", "ders calis", "çalışacağım", "calisacagim", "odaklan", "kod yazacağım", "kod yazacagim")):
        return {
            "intent": "study_session",
            "seconds": seconds or (25 * 60),
            "label": "Ders / Odak Oturumu",
        }

    # 2) Mola
    if any(k in low for k in ("mola ver", "dinleneceğim", "dinlenecegim", "kısa ara", "kisa ara")):
        return {
            "intent": "break_session",
            "seconds": seconds or (5 * 60),
            "label": "Mola",
        }

    # 3) Sistem / performans şikayeti veya sorgusu
    if any(k in low for k in ("yavaşladı", "yavasladi", "kasıyor", "kasiyor", "ısındı", "isindi", "ne durumda", "sistem nasıl", "sistem nasil", "şarjım kaç", "sarjim kac")):
        return {"intent": "system_check"}

    # 4) Kapanış / temizlik / kilit
    if any(k in low for k in ("ortamı temizle", "ortami temizle", "işimi bitirdim", "isimi bitirdim", "kalkıyorum", "kalkiyorum", "yatıyorum", "yatiyorum")):
        return {"intent": "shutdown_routine"}

    # 5) Doğal dille dosya/not arama
    m_search = re.search(r"(?:notlarımda|notlarimda|dosyalarımda|dosyalarimda|projede)\s+(.+?)\s+(?:ara|bul|nerede)", low)
    if m_search:
        return {"intent": "rag_search", "query": m_search.group(1).strip()}

    return None


def dispatch_nlu(text: str) -> Optional[str]:
    """Cümleyi NLU ile analiz edip uygun modülü çalıştırır; eşleşme yoksa None döner."""
    parsed = parse_intent(text)
    if not parsed:
        return None

    intent = parsed["intent"]
    try:
        if intent == "study_session":
            from context_watcher import set_focus_mode
            from timer_reminder import start_timer
            _ok1, m1 = set_focus_mode(True)
            _ok2, m2 = start_timer(parsed["seconds"], parsed["label"])
            return f"[NLU: Çalışma Oturumu]\n- {m1}\n- {m2}"

        if intent == "break_session":
            from context_watcher import set_focus_mode
            from timer_reminder import start_timer
            _ok1, m1 = set_focus_mode(False)
            _ok2, m2 = start_timer(parsed["seconds"], parsed["label"])
            return f"[NLU: Mola Oturumu]\n- {m1}\n- {m2}"

        if intent == "system_check":
            from sys_monitor import format_system_report
            return "[NLU: Sistem Kontrolü]\n" + format_system_report()

        if intent == "shutdown_routine":
            from macro_engine import run_shutdown_routine
            return "[NLU: Kapanış Rutini]\n" + run_shutdown_routine()

        if intent == "rag_search":
            from local_rag import search_rag
            return "[NLU: Yerel Bilgi Tabanı]\n" + search_rag(parsed["query"])
    except Exception as exc:
        return f"NLU yürütme hatası ({intent}): {exc}"

    return None


if __name__ == "__main__":
    samples = [
        "Birazdan 15 dakikalığına ders çalışacağım",
        "Bilgisayar biraz yavaşladı gibi",
        "Notlarımda try_local_intent nerede",
        "İşimi bitirdim kalkıyorum",
    ]
    for s in samples:
        print(f"'{s}' -> {parse_intent(s)}")
