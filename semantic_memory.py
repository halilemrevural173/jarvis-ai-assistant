# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Yerel Vektör & Anlamsal Hafıza (Saf Python TF-IDF + Kosinüs Benzerliği, sıfır API)."""

import datetime
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "semantic_memory.db"

_STOPWORDS = {
    "ve", "veya", "ile", "bir", "bu", "şu", "o", "de", "da", "mi", "mu", "mı", "mü",
    "için", "gibi", "daha", "en", "çok", "az", "var", "yok", "ne", "nasıl", "neden",
}


def _emit_safe(topic: str, payload: Dict) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="semantic_memory")
    except Exception:
        pass


def _tokenize(text: str) -> List[str]:
    low = (text or "").lower()
    words = re.findall(r"[a-zçğıöşü0-9_]{2,}", low)
    return [w for w in words if w not in _STOPWORDS]


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS docs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            tag TEXT DEFAULT 'genel',
            ts TEXT NOT NULL
        )
        """
    )
    con.commit()
    return con


def add_memory(text: str, tag: str = "genel") -> Tuple[bool, str]:
    clean = (text or "").strip()
    if not clean:
        return False, "Kaydedilecek metin boş olamaz."
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    con = _conn()
    try:
        con.execute("INSERT INTO docs (text, tag, ts) VALUES (?, ?, ?)", (clean, tag, ts))
        con.commit()
    finally:
        con.close()
    _emit_safe("semantic_memory.added", {"tag": tag, "len": len(clean)})
    return True, f"Anlamsal hafızaya eklendi [{tag}]: {clean[:80]}"


def _tfidf_vectors(docs: List[str]) -> Tuple[List[Dict[str, float]], Dict[str, float]]:
    toks_list = [_tokenize(d) for d in docs]
    n_docs = max(1, len(toks_list))
    df: Counter = Counter()
    for toks in toks_list:
        for t in set(toks):
            df[t] += 1
    idf: Dict[str, float] = {t: math.log((1 + n_docs) / (1 + c)) + 1.0 for t, c in df.items()}

    vecs: List[Dict[str, float]] = []
    for toks in toks_list:
        tf = Counter(toks)
        total = max(1, len(toks))
        vec = {t: (c / total) * idf.get(t, 1.0) for t, c in tf.items()}
        vecs.append(vec)
    return vecs, idf


def _cosine(v1: Dict[str, float], v2: Dict[str, float]) -> float:
    if not v1 or not v2:
        return 0.0
    common = set(v1.keys()) & set(v2.keys())
    if not common:
        return 0.0
    dot = sum(v1[k] * v2[k] for k in common)
    n1 = math.sqrt(sum(v * v for v in v1.values()))
    n2 = math.sqrt(sum(v * v for v in v2.values()))
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    return dot / (n1 * n2)


def search_semantic(query: str, limit: int = 5) -> str:
    q = (query or "").strip()
    if not q:
        return "Aranacak ifadeyi belirtmelisin (örnek: 'anlamsal ara: odaklanma ve pomodoro')."

    con = _conn()
    try:
        rows = con.execute("SELECT text, tag, ts FROM docs ORDER BY id DESC").fetchall()
    finally:
        con.close()

    if not rows:
        return "Anlamsal hafıza henüz boş. 'anlamsal kaydet: <not>' ile veri ekleyebilirsin."

    texts = [r[0] for r in rows] + [q]
    vecs, _idf = _tfidf_vectors(texts)
    q_vec = vecs[-1]

    scored = []
    for idx, (txt, tag, ts) in enumerate(rows):
        sim = _cosine(vecs[idx], q_vec)
        if sim > 0.0:
            scored.append((sim, txt, tag, ts))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        return f"'{q}' için anlamsal olarak yakın bir kayıt bulunamadı."

    lines = [f"Anlamsal Hafıza Sonuçları ('{q}'):"]
    for sim, txt, tag, ts in scored[: max(1, limit)]:
        lines.append(f"- [{sim:.2f}] ({tag} | {ts}) {txt}")
    return "\n".join(lines)


def format_semantic_status() -> str:
    con = _conn()
    try:
        total = con.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
        rows = con.execute("SELECT text FROM docs").fetchall()
    finally:
        con.close()
    vocab = set()
    for (t,) in rows:
        vocab.update(_tokenize(t))
    return (
        "Anlamsal Hafıza (Semantic Memory) Durumu:\n"
        f"- Kayıtlı belge/not: {total}\n"
        f"- Kelime dağarcığı (vektör boyutu): {len(vocab)}"
    )


if __name__ == "__main__":
    add_memory("Pomodoro tekniği ile 25 dakika odaklanıp 5 dakika mola vermek verimi artırır.", tag="verim")
    add_memory("ESP32 OLED göz paketi event_bus üzerinden JSON olarak yayınlanıyor.", tag="mimari")
    print(format_semantic_status())
    print(search_semantic("ders odaklanma mola"))