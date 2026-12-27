# -*- coding: utf-8 -*-
"""Robot Core v35.7 — Aşama 4: Bağlam Duyarlı Ses Tanıma (Context-Aware Voice Normalization)."""

import re
from typing import Any, Dict, List, Optional, Tuple


# Türkçe ses tanıma motorlarının sık karıştırdığı fonetik ifadeler / kısaltmalar
PHONETIC_REPLACEMENTS: List[Tuple[str, str]] = [
    (r"\bpomo\s*dor[ou]?\b", "pomodoro"),
    (r"\bci\s*es\b", "GS"),
    (r"\bg\s*s\b", "GS"),
    (r"\be\s*f\s*bir\b", "F1"),
    (r"\bf\s*bir\b", "F1"),
    (r"\by\s*k\s*s\b", "YKS"),
    (r"\bt\s*y\s*t\b", "TYT"),
    (r"\ba\s*y\s*t\b", "AYT"),
    (r"\bbina\s*ural\b", "binaural"),
    (r"\bambi\s*yans\b", "ambiyans"),
    (r"\bspotifay\b", "Spotify"),
    (r"\bdiskord\b", "Discord"),
    (r"\bcimbom\b", "Galatasaray"),
]

# Kısa belirsiz sesli komutların aktif bağlama göre çözümü
CONTEXT_COMMAND_MAP: Dict[str, Dict[str, str]] = {
    "flashcard": {
        "geç": "sonraki kart",
        "gec": "sonraki kart",
        "pas": "sonraki kart",
        "bilmiyorum": "cevabı göster",
        "cevabı göster": "cevabı göster",
        "bitti": "/tekrar",
    },
    "pomodoro": {
        "dur": "/pomo dur",
        "durdur": "/pomo dur",
        "kapat": "/pomo dur",
        "ne kadar kaldı": "/pomo durum",
        "süre": "/pomo durum",
        "durum": "/pomo durum",
    },
    "matchday": {
        "skor": "/gs_mac",
        "kaç kaç": "/gs_mac",
        "kac kac": "/gs_mac",
        "maç": "/gs_mac",
        "mac": "/gs_mac",
        "ne zaman": "/gs_mac",
    },
    "news": {
        "oku": "/haber_oku",
        "özetle": "/haber",
        "ozetle": "/haber",
        "son dakika": "/haber gundem",
        "teknoloji": "/haber teknoloji",
        "spor": "/haber spor",
        "ekonomi": "/haber ekonomi",
    },
    "coding": {
        "bunu analiz et": "/kod_analiz",
        "hatayı bul": "/kod_analiz",
        "kodu incele": "/kod_analiz",
    },
}


def build_voice_context_snapshot(
    active_window: str = "",
    flashcard_mode: bool = False,
    pomo_active: bool = False,
    gs_matchday: bool = False,
    last_reply: str = "",
    active_tasks: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Aktif oturum ve masaüstü durumundan ses tanıma bağlam özeti üretir."""
    win_low = (active_window or "").lower()
    is_coding = any(k in win_low for k in ("visual studio code", "vscode", "pycharm", "cursor", "intellij"))
    last_low = (last_reply or "").lower()
    in_news_context = any(k in last_low for k in ("haber", "gündem", "gundem", "manşet", "manset"))

    tags: List[str] = []
    if flashcard_mode:
        tags.append("flashcard")
    if pomo_active:
        tags.append("pomodoro")
    if gs_matchday:
        tags.append("matchday")
    if in_news_context:
        tags.append("news")
    if is_coding:
        tags.append("coding")

    return {
        "active_window": active_window,
        "flashcard_mode": bool(flashcard_mode),
        "pomo_active": bool(pomo_active),
        "gs_matchday": bool(gs_matchday),
        "is_coding": is_coding,
        "in_news_context": in_news_context,
        "tags": tags,
        "task_hints": list(active_tasks or [])[:5],
    }


def apply_phonetic_fixes(text: str) -> str:
    """Bilinen Türkçe STT fonetik hatalarını düzeltir."""
    out = re.sub(r"\s+", " ", (text or "").strip())
    if not out:
        return ""
    for pattern, repl in PHONETIC_REPLACEMENTS:
        out = re.sub(pattern, repl, out, flags=re.IGNORECASE)
    return out


def normalize_voice_transcript(
    raw_text: str,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Optional[str]]:
    """Sesli komutu bağlama göre düzeltir ve varsa doğrudan '/' komutu eşleştirir.

    Döndürür: (normalized_text, matched_context_tag)
    """
    cleaned = apply_phonetic_fixes(raw_text)
    if not cleaned:
        return "", None

    low = cleaned.lower().strip(" .,!?;:")
    ctx = context or {}
    tags = ctx.get("tags") or []

    # 1) Doğrudan haber tetikleyicileri
    if re.fullmatch(r"(haberler|gündem|gundem|son haberler|haberleri oku|haber oku)", low):
        if "oku" in low:
            return "/haber_oku gundem", "news"
        return "/haber gundem", "news"

    m_news = re.match(r"^(teknoloji|spor|ekonomi|bilim|dünya|dunya|gündem|gundem)\s+haberleri?(?:ni)?\s*(oku|özetle|ozetle)?$", low)
    if m_news:
        cat = m_news.group(1).replace("ü", "u").replace("ı", "i")
        if cat == "gundem":
            cat = "gundem"
        cmd = "/haber_oku" if (m_news.group(2) == "oku") else "/haber"
        return f"{cmd} {cat}", "news"

    # 2) Aktif bağlam etiketlerine göre kısa komut çözümü
    for tag in tags:
        mapping = CONTEXT_COMMAND_MAP.get(tag, {})
        if low in mapping:
            return mapping[low], tag

    # 3) Kod editöründeyken "bunu oku/çöz" gibi belirsiz ifadeler
    if ctx.get("is_coding") and low in ("bunu düzelt", "bunu duzelt", "hata ne", "neden çalışmıyor"):
        return "/kod_analiz", "coding"

    return cleaned, None


def format_voice_context_report(context: Dict[str, Any]) -> str:
    """/ses_baglam komutu için okunaklı durum raporu döndürür."""
    tags = ", ".join(context.get("tags") or []) or "genel"
    win = context.get("active_window") or "Bilinmiyor"
    tasks = context.get("task_hints") or []
    task_txt = ", ".join(tasks[:3]) if tasks else "Açık görev yok"
    return (
        f"Ses Bağlamı -> Etiketler: [{tags}] | Aktif Pencere: {win} | "
        f"Pomodoro: {'Açık' if context.get('pomo_active') else 'Kapalı'} | "
        f"Flashcard: {'Açık' if context.get('flashcard_mode') else 'Kapalı'} | "
        f"Öne Çıkan Görevler: {task_txt}"
    )
