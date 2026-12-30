# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Aşama 4: Haber Modülü (RSS Çekme, 15 dk Önbellek, Kategoriler & Tek Cümle Özet)."""

import html
import re
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from typing import Callable, Dict, List, Optional, Tuple

NEWS_FEEDS: Dict[str, List[Tuple[str, str]]] = {
    "gundem": [
        ("TRT Haber", "https://www.trthaber.com/sondakika.rss"),
        ("Google News TR", "https://news.google.com/rss?hl=tr&gl=TR&ceid=TR:tr"),
    ],
    "teknoloji": [
        ("TRT Bilim/Teknoloji", "https://www.trthaber.com/bilim_teknoloji_articles.rss"),
        ("Google News Tech", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=tr&gl=TR&ceid=TR:tr"),
    ],
    "spor": [
        ("TRT Spor", "https://www.trthaber.com/spor_articles.rss"),
        ("Google News Spor", "https://news.google.com/rss/headlines/section/topic/SPORTS?hl=tr&gl=TR&ceid=TR:tr"),
    ],
    "ekonomi": [
        ("TRT Ekonomi", "https://www.trthaber.com/ekonomi_articles.rss"),
        ("Google News Ekonomi", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=tr&gl=TR&ceid=TR:tr"),
    ],
    "bilim": [
        ("Google News Bilim", "https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=tr&gl=TR&ceid=TR:tr"),
    ],
    "dunya": [
        ("TRT Dünya", "https://www.trthaber.com/dunya_articles.rss"),
        ("Google News Dünya", "https://news.google.com/rss/headlines/section/topic/WORLD?hl=tr&gl=TR&ceid=TR:tr"),
    ],
}

_CATEGORY_ALIASES: Dict[str, str] = {
    "gündem": "gundem",
    "genel": "gundem",
    "son": "gundem",
    "sondakika": "gundem",
    "tekno": "teknoloji",
    "tech": "teknoloji",
    "bilim_teknoloji": "teknoloji",
    "gs": "spor",
    "futbol": "spor",
    "finans": "ekonomi",
    "borsa": "ekonomi",
    "dünya": "dunya",
    "world": "dunya",
}

_CACHE_TTL_SEC = 900.0  # 15 dakika
_news_cache: Dict[str, Tuple[float, List[Dict[str, str]]]] = {}
_news_lock = threading.Lock()


def normalize_category(category: str = "gundem") -> str:
    raw = (category or "gundem").strip().lower()
    raw = raw.replace("ı", "i").replace("ğ", "g").replace("ş", "s").replace("ç", "c").replace("ö", "o")
    if raw in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[raw]
    if raw == "gundem" or raw in NEWS_FEEDS:
        return raw
    raw_u = raw.replace("ü", "u")
    if raw_u in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[raw_u]
    return raw_u if raw_u in NEWS_FEEDS else "gundem"


def _strip_html(text: str) -> str:
    clean = html.unescape(text or "")
    clean = re.sub(r"<[^>]+>", " ", clean)
    return re.sub(r"\s+", " ", clean).strip()


def _first_sentence(text: str, max_len: int = 240) -> str:
    """Metinden ilk tam cümleyi çıkarır; kelime ortasından kesmez."""
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return ""
    m = re.search(r"^(.{20,}?[.!?])(\s|$)", clean)
    if m:
        return m.group(1).strip()
    if len(clean) <= max_len:
        return clean
    return clean[:max_len].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def parse_rss_items(xml_bytes: bytes, source_name: str = "RSS", limit: int = 5) -> List[Dict[str, str]]:
    """RSS/Atom XML içeriğinden başlık, tek cümle özet, bağlantı ve tarih listesi çıkarır."""
    root = ET.fromstring(xml_bytes)
    items: List[Dict[str, str]] = []

    # RSS 2.0 <item>
    for el in root.findall(".//item"):
        title = _strip_html(el.findtext("title") or "")
        desc = _strip_html(el.findtext("description") or "")
        link = (el.findtext("link") or "").strip()
        pub = (el.findtext("pubDate") or "").strip()
        if title:
            items.append({
                "source": source_name,
                "title": title,
                "summary": _first_sentence(desc),
                "link": link,
                "published": pub,
            })
            if len(items) >= max(1, int(limit)):
                return items

    # Atom <entry> fallback
    ns = {"a": "http://www.w3.org/2005/Atom"}
    for el in root.findall(".//a:entry", ns):
        title = _strip_html(el.findtext("a:title", "", ns))
        desc = _strip_html(el.findtext("a:summary", "", ns))
        link_el = el.find("a:link", ns)
        link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
        pub = (el.findtext("a:updated", "", ns) or "").strip()
        if title:
            items.append({
                "source": source_name,
                "title": title,
                "summary": _first_sentence(desc),
                "link": link,
                "published": pub,
            })
            if len(items) >= max(1, int(limit)):
                return items

    return items


def fetch_news(
    category: str = "gundem",
    limit: int = 5,
    force_refresh: bool = False,
    url_opener: Optional[Callable[[str, int], bytes]] = None,
    timeout: int = 7,
) -> List[Dict[str, str]]:
    """Seçilen kategori için önbellekli RSS haberlerini döndürür."""
    cat = normalize_category(category)
    lim = max(1, min(15, int(limit or 5)))
    now = time.time()

    if not force_refresh:
        with _news_lock:
            cached = _news_cache.get(cat)
            if cached and (now - cached[0]) <= _CACHE_TTL_SEC:
                return cached[1][:lim]

    def _default_open(url: str, to_sec: int) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": "JarvisRobotCore/35.10"})
        with urllib.request.urlopen(req, timeout=to_sec) as resp:
            return resp.read()

    opener = url_opener or _default_open
    feeds = NEWS_FEEDS.get(cat, NEWS_FEEDS["gundem"])
    for src_name, url in feeds:
        try:
            raw = opener(url, timeout)
            items = parse_rss_items(raw, source_name=src_name, limit=max(lim, 8))
            if items:
                with _news_lock:
                    _news_cache[cat] = (now, items)
                return items[:lim]
        except Exception:
            continue

    with _news_lock:
        cached = _news_cache.get(cat)
        if cached:
            return cached[1][:lim]
    return []


def format_news_report(
    category: str = "gundem",
    limit: int = 5,
    force_refresh: bool = False,
    url_opener: Optional[Callable[[str, int], bytes]] = None,
) -> str:
    cat = normalize_category(category)
    items = fetch_news(cat, limit=limit, force_refresh=force_refresh, url_opener=url_opener)
    if not items:
        return f"'{cat}' kategorisinde güncel haber çekilemedi (internet veya RSS kaynağı kontrol edilsin)."
    lines = [f"Güncel Haberler [{cat.upper()}] ({items[0]['source']}):"]
    for idx, it in enumerate(items, 1):
        lines.append(f"{idx}. {it['title']}")
        if it.get("summary") and it["summary"].lower() != it["title"].lower():
            lines.append(f"  {it['summary']}")
    return "\n".join(lines)


def build_news_speech_text(
    category: str = "gundem",
    limit: int = 4,
    url_opener: Optional[Callable[[str, int], bytes]] = None,
) -> str:
    cat = normalize_category(category)
    items = fetch_news(cat, limit=limit, url_opener=url_opener)
    if not items:
        return f"{cat} kategorisinde şu an haber başlığı alınamadı."
    parts = []
    for it in items:
        title = it["title"].rstrip(".")
        summary = (it.get("summary") or "").strip()
        if summary and summary.lower() != it["title"].lower():
            parts.append(f"{title}. {summary}")
        else:
            parts.append(f"{title}.")
    return f"{cat} başlıkları: " + " ".join(parts)


def clear_news_cache() -> None:
    with _news_lock:
        _news_cache.clear()
