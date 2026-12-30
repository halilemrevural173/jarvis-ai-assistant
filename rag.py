# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Yerel Ders Notu Hibrit RAG (FTS5 + Binary float32 BLOB Vektör + RRF).

Aşama 2 Optimizasyonları:
- Vektörler JSON metin (vec_json) yerine binary float32 BLOB (vec_blob) olarak saklanır (~4x daha az disk/RAM).
- Mevcut vec_json kayıtları otomatik olarak vec_blob formatına taşınır.
- search_notes_rag() içindeki her aramada disk tarayan index_notes_folder(memory) çağrısı kaldırıldı;
  indeksleme yalnızca açılışta ve /rag_yenile komutuyla (veya auto_index=True ile) çalıştırılır.
- Ollama embedding isteklerine keep_alive="0" eklendi (boşta RAM kullanımı sıfırlanır).
"""

from array import array
import json
import math
import os
import re
import sqlite3
import urllib.request
from typing import List, Dict, Any, Optional, Tuple

from settings import NOTES_DIR, HAS_PYPDF
if HAS_PYPDF:
    from pypdf import PdfReader
else:
    PdfReader = None

# Ollama embedding ayarları
OLLAMA_EMBED_URL = os.environ.get("OLLAMA_EMBED_URL", "http://127.0.0.1:11434/api/embeddings")
OLLAMA_EMBED_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")
OLLAMA_EMBED_TIMEOUT = float(os.environ.get("OLLAMA_EMBED_TIMEOUT", "2.0"))
OLLAMA_EMBED_KEEP_ALIVE = os.environ.get("OLLAMA_KEEP_ALIVE", "0").strip() or "0"


def _pack_vector(vec: List[float]) -> bytes:
    """Float listesini sıkıştırılmış float32 binary BLOB (bytes) formatına çevirir."""
    arr = array("f", vec)
    return arr.tobytes()


def _unpack_vector(blob: bytes) -> array:
    """float32 binary BLOB verisini hızlıca array('f') nesnesine dönüştürür."""
    arr = array("f")
    arr.frombytes(blob)
    return arr


def _ensure_vec_table(conn: sqlite3.Connection) -> None:
    """rag_vectors tablosunu float32 BLOB şemasıyla oluşturur ve eski vec_json kayıtlarını taşır."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS rag_vectors (
            chunk_id INTEGER PRIMARY KEY,
            model TEXT NOT NULL,
            vec_blob BLOB NOT NULL,
            FOREIGN KEY(chunk_id) REFERENCES rag_chunks(id) ON DELETE CASCADE
        )
        """
    )
    cols = {r[1] for r in conn.execute("PRAGMA table_info(rag_vectors)").fetchall()}
    if "vec_blob" not in cols:
        conn.execute("ALTER TABLE rag_vectors ADD COLUMN vec_blob BLOB")
    if "vec_json" in cols:
        legacy_rows = conn.execute(
            "SELECT chunk_id, vec_json FROM rag_vectors "
            "WHERE (vec_blob IS NULL OR length(vec_blob) = 0) AND vec_json IS NOT NULL"
        ).fetchall()
        updates: List[Tuple[bytes, int]] = []
        for cid, vjson in legacy_rows:
            try:
                parsed = json.loads(vjson)
                if isinstance(parsed, list) and parsed:
                    updates.append((_pack_vector([float(x) for x in parsed]), cid))
            except Exception:
                continue
        if updates:
            conn.executemany("UPDATE rag_vectors SET vec_blob = ? WHERE chunk_id = ?", updates)
            conn.commit()


def _get_embedding(text: str) -> Optional[List[float]]:
    """Yerel Ollama üzerinden embedding vektörü üretir; kapalıysa None döner."""
    payload = json.dumps({
        "model": OLLAMA_EMBED_MODEL,
        "prompt": (text or "")[:1500],
        "keep_alive": OLLAMA_EMBED_KEEP_ALIVE,
    }).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_EMBED_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=OLLAMA_EMBED_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            vec = data.get("embedding")
            if isinstance(vec, list) and vec:
                return [float(x) for x in vec]
    except Exception:
        return None
    return None


def _cosine_similarity(a: Any, b: Any) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _chunk_text(text: str, max_chars: int = 750) -> List[str]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []
    chunks = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + max_chars)
        if end < len(clean):
            sp = clean.rfind(" ", start + max_chars // 2, end)
            if sp > start:
                end = sp
        part = clean[start:end].strip()
        if len(part) >= 20:
            chunks.append(part)
        start = end
    return chunks


def _sync_missing_vectors(memory, limit: int = 40) -> int:
    """Vektörü henüz hesaplanmamış rag_chunks satırlarını Ollama ile tamamlar (float32 BLOB)."""
    with memory.lock:
        _ensure_vec_table(memory.conn)
        rows = memory.conn.execute(
            """
            SELECT c.id, c.content
            FROM rag_chunks c
            LEFT JOIN rag_vectors v ON v.chunk_id = c.id AND v.model = ?
            WHERE v.chunk_id IS NULL OR v.vec_blob IS NULL OR length(v.vec_blob) = 0
            LIMIT ?
            """,
            (OLLAMA_EMBED_MODEL, limit),
        ).fetchall()

    if not rows:
        return 0

    added = 0
    to_insert: List[Tuple[int, str, bytes]] = []
    for cid, content in rows:
        vec = _get_embedding(content)
        if vec is None:
            # Ollama kapalı veya erişilemiyor; döngüyü bekletmeden çık
            break
        to_insert.append((cid, OLLAMA_EMBED_MODEL, _pack_vector(vec)))
        added += 1

    if to_insert:
        with memory.lock:
            memory.conn.executemany(
                "INSERT OR REPLACE INTO rag_vectors (chunk_id, model, vec_blob) VALUES (?, ?, ?)",
                to_insert,
            )
            memory.conn.commit()
    return added


def index_notes_folder(memory) -> int:
    """ders_notlari/ klasörünü tarar; değişen/yeni dosyaları FTS5 ve float32 BLOB olarak indeksler."""
    if not os.path.isdir(NOTES_DIR):
        return 0
    indexed_files = 0
    seen_files = set()
    with memory.lock:
        _ensure_vec_table(memory.conn)

    for fn in os.listdir(NOTES_DIR):
        fp = os.path.join(NOTES_DIR, fn)
        if not os.path.isfile(fp):
            continue
        ext = os.path.splitext(fn)[1].lower()
        if ext not in (".txt", ".md", ".pdf"):
            continue
        seen_files.add(fn)
        mtime = os.path.getmtime(fp)
        with memory.lock:
            row = memory.conn.execute(
                "SELECT MAX(mtime) FROM rag_chunks WHERE filename = ?", (fn,)
            ).fetchone()
            if row and row[0] is not None and abs(float(row[0]) - mtime) < 0.01:
                continue

        # Eski indeks kaydını yalnızca yeni içerik başarıyla okunduktan sonra değiştir.
        rows_to_insert = []
        try:
            if ext == ".pdf" and HAS_PYPDF and PdfReader is not None:
                reader = PdfReader(fp)
                for p_idx, page in enumerate(reader.pages, start=1):
                    txt = page.extract_text() or ""
                    for ch in _chunk_text(txt):
                        rows_to_insert.append((fn, p_idx, ch, mtime))
            elif ext in (".txt", ".md"):
                with open(fp, "r", encoding="utf-8", errors="replace") as f:
                    raw = f.read()
                for p_idx, ch in enumerate(_chunk_text(raw), start=1):
                    rows_to_insert.append((fn, p_idx, ch, mtime))
            else:
                continue
        except Exception:
            continue

        with memory.lock:
            old_ids = [
                r[0] for r in memory.conn.execute(
                    "SELECT id FROM rag_chunks WHERE filename = ?", (fn,)
                ).fetchall()
            ]
            if old_ids:
                placeholders = ",".join("?" * len(old_ids))
                memory.conn.execute(
                    f"DELETE FROM rag_vectors WHERE chunk_id IN ({placeholders})", old_ids
                )
            memory.conn.execute("DELETE FROM rag_chunks WHERE filename = ?", (fn,))
            if rows_to_insert:
                memory.conn.executemany(
                    "INSERT INTO rag_chunks (filename, page_no, content, mtime) VALUES (?, ?, ?, ?)",
                    rows_to_insert,
                )
            memory.conn.commit()
        if rows_to_insert:
            indexed_files += 1

    with memory.lock:
        existing = {
            r[0] for r in memory.conn.execute("SELECT DISTINCT filename FROM rag_chunks").fetchall()
        }
        stale = existing - seen_files
        for sfn in stale:
            old_ids = [
                r[0] for r in memory.conn.execute(
                    "SELECT id FROM rag_chunks WHERE filename = ?", (sfn,)
                ).fetchall()
            ]
            if old_ids:
                placeholders = ",".join("?" * len(old_ids))
                memory.conn.execute(
                    f"DELETE FROM rag_vectors WHERE chunk_id IN ({placeholders})", old_ids
                )
            memory.conn.execute("DELETE FROM rag_chunks WHERE filename = ?", (sfn,))
        if stale:
            memory.conn.commit()

    # Eksik vektörleri sırayla tamamlamayı dene (Ollama kapalıysa anında geçer)
    _sync_missing_vectors(memory, limit=40)
    return indexed_files


def _rrf_merge(
    fts_ids: List[int], vec_ids: List[int], k: int = 60
) -> List[Tuple[int, float]]:
    """Reciprocal Rank Fusion ile FTS5 ve vektör sıralamalarını birleştirir."""
    scores: Dict[int, float] = {}
    for rank, cid in enumerate(fts_ids, start=1):
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
    for rank, cid in enumerate(vec_ids, start=1):
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


def search_notes_rag(
    memory, query: str, top_k: int = 5, auto_index: bool = False
) -> List[Dict[str, Any]]:
    """Hibrit FTS5 + float32 BLOB vektör araması. Varsayılan olarak disk taraması yapmaz."""
    q = (query or "").strip()
    if not q:
        return []
    if auto_index:
        index_notes_folder(memory)

    candidate_k = max(top_k * 2, 10)
    fts_ids: List[int] = []
    vec_ids: List[int] = []

    with memory.lock:
        _ensure_vec_table(memory.conn)
        # 1) FTS5 / BM25 araması
        if memory.has_fts5:
            fq = memory._fts_safe_query(q)
            if fq:
                try:
                    rows = memory.conn.execute(
                        "SELECT c.id FROM rag_fts f "
                        "JOIN rag_chunks c ON c.id = f.rowid "
                        "WHERE rag_fts MATCH ? LIMIT ?",
                        (fq, candidate_k),
                    ).fetchall()
                    fts_ids = [r[0] for r in rows]
                except sqlite3.OperationalError:
                    pass
        if not fts_ids:
            rows = memory.conn.execute(
                "SELECT id FROM rag_chunks WHERE content LIKE ? LIMIT ?",
                (f"%{q}%", candidate_k),
            ).fetchall()
            fts_ids = [r[0] for r in rows]

        # Vektör tablosunda BLOB kayıt var mı?
        vec_rows = memory.conn.execute(
            "SELECT chunk_id, vec_blob FROM rag_vectors "
            "WHERE model = ? AND vec_blob IS NOT NULL AND length(vec_blob) > 0",
            (OLLAMA_EMBED_MODEL,),
        ).fetchall()

    # 2) Vektör (anlamsal) arama
    if vec_rows:
        q_vec = _get_embedding(q)
        if q_vec:
            q_arr = array("f", q_vec)
            scored: List[Tuple[int, float]] = []
            for cid, blob in vec_rows:
                try:
                    v = _unpack_vector(blob)
                    sim = _cosine_similarity(q_arr, v)
                    if sim > 0.20:
                        scored.append((cid, sim))
                except Exception:
                    continue
            scored.sort(key=lambda x: x[1], reverse=True)
            vec_ids = [cid for cid, _ in scored[:candidate_k]]

    # 3) RRF ile birleştir
    if fts_ids and vec_ids:
        merged_ids = [cid for cid, _ in _rrf_merge(fts_ids, vec_ids)[:top_k]]
    elif vec_ids:
        merged_ids = vec_ids[:top_k]
    else:
        merged_ids = fts_ids[:top_k]

    if not merged_ids:
        return []

    placeholders = ",".join("?" * len(merged_ids))
    with memory.lock:
        rows = memory.conn.execute(
            f"SELECT id, filename, page_no, content FROM rag_chunks WHERE id IN ({placeholders})",
            merged_ids,
        ).fetchall()

    by_id = {r[0]: {"file": r[1], "page": r[2], "snippet": r[3][:320]} for r in rows}
    return [by_id[cid] for cid in merged_ids if cid in by_id]


def format_rag_results(memory, query: str, top_k: int = 5) -> str:
    hits = search_notes_rag(memory, query, top_k=top_k)
    if not hits:
        return f"'{query}' için ders_notlari/ içinde eşleşme bulunamadı."
    return "Ders Notu Eşleşmeleri:\n" + "\n".join(
        f"- [{h['file']} | s.{h['page']}] {h['snippet']}" for h in hits
    )
