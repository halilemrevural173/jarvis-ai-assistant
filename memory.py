# -*- coding: utf-8 -*-
"""Robot Core v35.10 — SQLite WAL Veritabanı (WAL-Duyarlı Atomik Yedek + Güvenli Geri Yükleme + FTS5 + SM-2)."""

import os
import re
import glob
import time
import shutil
import random
import sqlite3
import zipfile
import threading
from datetime import datetime, timedelta
from typing import List, Optional, Tuple, Dict, Any

import settings
import security

from settings import (
    DB_FILE, BACKUP_DIR, EXPORTS_DIR, LOGS_DIR, QUICK_NOTES_FILE, SETTINGS_FILE,
    TR_TZ, ASSISTANT_NAME, WEEKLY_STUDY_TARGET_MIN, DEFAULT_MONTHLY_BUDGET_TL,
    get_state, set_state, log_event, tr_lower, detect_session_group,
    push_undo, push_ui_alert,
)
from security import mask_sensitive_text, encrypt_bytes_with_password


def _sqlite_integrity_ok(db_path: str) -> bool:
    """Verilen SQLite dosyasının okunabilir ve bütünlüğünün sağlam olduğunu doğrular."""
    if not db_path or not os.path.exists(db_path) or os.path.getsize(db_path) == 0:
        return False
    conn = None
    try:
        conn = sqlite3.connect(db_path, timeout=5.0)
        chk = conn.execute("PRAGMA integrity_check").fetchone()
        return bool(chk and str(chk[0]).lower() == "ok")
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


class MemoryManager:
    def __init__(self, db_path: str = DB_FILE):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.lock = threading.RLock()
        self._compressing_sessions = set()
        self.has_fts5 = False
        self._init_tables()
        if hasattr(security, "bind_session_store"):
            security.bind_session_store(self)
        self.current_session_id = self.create_session()

    def _init_tables(self):
        with self.lock:
            c = self.conn.cursor()
            c.execute("""CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, grp TEXT DEFAULT 'Genel',
                summary TEXT DEFAULT '', pinned INTEGER DEFAULT 0, updated_at REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, role TEXT,
                text TEXT, timestamp REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, fact TEXT UNIQUE, updated_at REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT, rule TEXT UNIQUE)""")
            c.execute("""CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, due_date TEXT,
                priority INTEGER DEFAULT 3, done INTEGER DEFAULT 0, done_at REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT, trigger_at REAL,
                recurrence TEXT DEFAULT 'none', triggered INTEGER DEFAULT 0)""")
            c.execute("""CREATE TABLE IF NOT EXISTS study_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT, minutes INTEGER, timestamp REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS exam_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT, exam_type TEXT, subject TEXT,
                correct INTEGER, wrong INTEGER, net REAL, target_net REAL DEFAULT 0, timestamp REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS topic_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT, exam_type TEXT, subject TEXT,
                topic TEXT UNIQUE, done INTEGER DEFAULT 0)""")
            c.execute("""CREATE TABLE IF NOT EXISTS mistake_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT, topic TEXT,
                reason TEXT, note TEXT, timestamp REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS watch_progress (
                title TEXT PRIMARY KEY, spot TEXT, updated_at REAL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS habits (
                name TEXT PRIMARY KEY, streak INTEGER DEFAULT 0, last_day TEXT DEFAULT '')""")
            c.execute("""CREATE TABLE IF NOT EXISTS habit_logs (
                day_str TEXT NOT NULL, name TEXT NOT NULL, PRIMARY KEY(day_str, name))""")
            c.execute("""CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT, amount REAL NOT NULL,
                category TEXT NOT NULL, note TEXT DEFAULT '', timestamp REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS countdowns (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, target_date TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, reason TEXT DEFAULT '',
                outcome TEXT DEFAULT '', status TEXT DEFAULT 'acik', created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS mood_logs (
                day_str TEXT PRIMARY KEY, score INTEGER NOT NULL, note TEXT DEFAULT '', updated_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS zettel_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, content TEXT NOT NULL,
                tags TEXT DEFAULT '', last_opened REAL NOT NULL, created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS anti_todo (
                id INTEGER PRIMARY KEY AUTOINCREMENT, habit TEXT UNIQUE NOT NULL,
                violations INTEGER DEFAULT 0, created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS expiring_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL,
                expires_at REAL NOT NULL, created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS quote_vault (
                id INTEGER PRIMARY KEY AUTOINCREMENT, quote TEXT NOT NULL,
                source TEXT DEFAULT 'Kişisel', created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS dream_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
                motifs TEXT DEFAULT '', created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS kg_edges (
                id INTEGER PRIMARY KEY AUTOINCREMENT, src TEXT NOT NULL, rel TEXT NOT NULL,
                dst TEXT NOT NULL, weight REAL DEFAULT 1.0, updated_at REAL NOT NULL,
                UNIQUE(src, rel, dst))""")
            c.execute("""CREATE TABLE IF NOT EXISTS project_milestones (
                id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT NOT NULL,
                step_title TEXT NOT NULL, done INTEGER DEFAULT 0, created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS personal_glossary (
                term TEXT PRIMARY KEY, definition TEXT NOT NULL, updated_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS episodic_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL,
                summary TEXT NOT NULL, context_tag TEXT DEFAULT 'genel', timestamp REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS wait48_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT NOT NULL, due_ts REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS daily_checklist (
                id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, done INTEGER DEFAULT 0)""")
            c.execute("""CREATE TABLE IF NOT EXISTS automation_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
                trigger_type TEXT NOT NULL, trigger_value TEXT NOT NULL,
                actions_json TEXT NOT NULL, cooldown_sec INTEGER DEFAULT 1800,
                enabled INTEGER DEFAULT 1, fire_count INTEGER DEFAULT 0, created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                monthly_tl REAL NOT NULL, renew_day INTEGER DEFAULT 1)""")
            c.execute("""CREATE TABLE IF NOT EXISTS subtasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT, parent_task_id INTEGER NOT NULL,
                title TEXT NOT NULL, done INTEGER DEFAULT 0)""")
            c.execute("""CREATE TABLE IF NOT EXISTS reading_list (
                id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT NOT NULL, note TEXT DEFAULT '')""")
            c.execute("""CREATE TABLE IF NOT EXISTS kv_store (
                ns TEXT NOT NULL, k TEXT NOT NULL, v TEXT NOT NULL, PRIMARY KEY(ns, k))""")
            c.execute("""CREATE TABLE IF NOT EXISTS pinned_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, text TEXT NOT NULL, created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS srs_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                front TEXT NOT NULL,
                back TEXT NOT NULL,
                topic TEXT DEFAULT 'Genel',
                reps INTEGER DEFAULT 0,
                interval_days INTEGER DEFAULT 1,
                ease REAL DEFAULT 2.5,
                due_ts REAL NOT NULL,
                created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS bill_reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                kind TEXT DEFAULT 'fatura',
                due_date TEXT NOT NULL,
                amount REAL DEFAULT 0,
                note TEXT DEFAULT '',
                done INTEGER DEFAULT 0,
                created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS daily_reflections (
                day_str TEXT PRIMARY KEY,
                best_moment TEXT DEFAULT '',
                tomorrow_first TEXT DEFAULT '',
                updated_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS rag_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                page_no INTEGER DEFAULT 1,
                content TEXT NOT NULL,
                mtime REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS web_sessions (
                token_hash TEXT PRIMARY KEY,
                created_at REAL NOT NULL,
                expires_at REAL NOT NULL,
                client_ip TEXT DEFAULT '',
                user_agent TEXT DEFAULT '')""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_web_sessions_exp ON web_sessions(expires_at)")
            self.conn.commit()

            for alter_sql in (
                "ALTER TABLE sessions ADD COLUMN grp TEXT DEFAULT 'Genel'",
                "ALTER TABLE sessions ADD COLUMN pinned INTEGER DEFAULT 0",
                "ALTER TABLE exam_scores ADD COLUMN target_net REAL DEFAULT 0",
                "ALTER TABLE tasks ADD COLUMN tags TEXT DEFAULT ''",
                "ALTER TABLE tasks ADD COLUMN recurrence TEXT DEFAULT 'none'",
            ):
                try:
                    c.execute(alter_sql)
                    self.conn.commit()
                except sqlite3.OperationalError:
                    pass

            # SQLite FTS5 tam metin arama (desteklenmiyorsa sessizce LIKE fallback)
            try:
                c.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
                    text, content='messages', content_rowid='id')""")
                c.execute("""CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages BEGIN
                    INSERT INTO messages_fts(rowid, text) VALUES (new.id, new.text); END""")
                c.execute("""CREATE TRIGGER IF NOT EXISTS messages_ad AFTER DELETE ON messages BEGIN
                    INSERT INTO messages_fts(messages_fts, rowid, text) VALUES ('delete', old.id, old.text); END""")
                c.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS zettel_fts USING fts5(
                    title, content, tags, content='zettel_notes', content_rowid='id')""")
                c.execute("""CREATE TRIGGER IF NOT EXISTS zettel_ai AFTER INSERT ON zettel_notes BEGIN
                    INSERT INTO zettel_fts(rowid, title, content, tags) VALUES (new.id, new.title, new.content, new.tags); END""")
                c.execute("""CREATE TRIGGER IF NOT EXISTS zettel_ad AFTER DELETE ON zettel_notes BEGIN
                    INSERT INTO zettel_fts(zettel_fts, rowid, title, content, tags) VALUES ('delete', old.id, old.title, old.content, old.tags); END""")
                c.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS rag_fts USING fts5(
                    content, content='rag_chunks', content_rowid='id')""")
                c.execute("""CREATE TRIGGER IF NOT EXISTS rag_ai AFTER INSERT ON rag_chunks BEGIN
                    INSERT INTO rag_fts(rowid, content) VALUES (new.id, new.content); END""")
                c.execute("""CREATE TRIGGER IF NOT EXISTS rag_ad AFTER DELETE ON rag_chunks BEGIN
                    INSERT INTO rag_fts(rag_fts, rowid, content) VALUES ('delete', old.id, old.content); END""")
                self.conn.commit()
                self.has_fts5 = True
            except sqlite3.OperationalError:
                self.has_fts5 = False

    def rebuild_fts(self):
        if not self.has_fts5:
            return
        with self.lock:
            for tbl in ("messages_fts", "zettel_fts", "rag_fts"):
                try:
                    self.conn.execute(f"INSERT INTO {tbl}({tbl}) VALUES('rebuild')")
                except Exception:
                    pass
            self.conn.commit()

    def reopen_from_backup(self, backup_path: str):
        # v35.10: Mevcut bağlantıyı kapatmadan ve -wal/-shm silmeden önce yedek dosyasını doğrula.
        if not _sqlite_integrity_ok(backup_path):
            raise ValueError(f"Yedek dosyası eksik veya bozuk: {backup_path}")
        with self.lock:
            try:
                self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            except Exception:
                pass
            try:
                self.conn.close()
            except Exception:
                pass
            for suffix in ("-wal", "-shm"):
                p = self.db_path + suffix
                if os.path.exists(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass
            src_conn = sqlite3.connect(backup_path, timeout=5.0)
            dst_conn = sqlite3.connect(self.db_path, timeout=5.0)
            try:
                src_conn.backup(dst_conn, pages=64)
                dst_conn.commit()
            finally:
                dst_conn.close()
                src_conn.close()
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.conn.execute("PRAGMA journal_mode=WAL;")
            self._init_tables()
            self.rebuild_fts()
            row = self.conn.execute("SELECT id FROM sessions ORDER BY updated_at DESC LIMIT 1").fetchone()
            self.current_session_id = row[0] if row else self.create_session()
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)

    # --- Kalıcı Web Oturumları (SHA-256) ---
    def save_web_session(self, token_hash: str, expires_at: float, client_ip: str = "", user_agent: str = ""):
        now = time.time()
        with self.lock:
            self.conn.execute("DELETE FROM web_sessions WHERE expires_at <= ?", (now,))
            self.conn.execute(
                "INSERT OR REPLACE INTO web_sessions (token_hash, created_at, expires_at, client_ip, user_agent) "
                "VALUES (?, ?, ?, ?, ?)",
                (str(token_hash), now, float(expires_at), str(client_ip or "")[:64], str(user_agent or "")[:160]),
            )
            self.conn.commit()

    def has_valid_web_session(self, token_hash: str, now_ts: Optional[float] = None) -> bool:
        now = time.time() if now_ts is None else float(now_ts)
        with self.lock:
            row = self.conn.execute(
                "SELECT expires_at FROM web_sessions WHERE token_hash = ?",
                (str(token_hash),),
            ).fetchone()
            if not row:
                return False
            if float(row[0]) > now:
                return True
            self.conn.execute("DELETE FROM web_sessions WHERE token_hash = ?", (str(token_hash),))
            self.conn.commit()
            return False

    def revoke_web_session(self, token_hash: str) -> bool:
        with self.lock:
            cur = self.conn.execute("DELETE FROM web_sessions WHERE token_hash = ?", (str(token_hash),))
            self.conn.commit()
            return cur.rowcount > 0

    def cleanup_expired_web_sessions(self, now_ts: Optional[float] = None) -> int:
        now = time.time() if now_ts is None else float(now_ts)
        with self.lock:
            cur = self.conn.execute("DELETE FROM web_sessions WHERE expires_at <= ?", (now,))
            self.conn.commit()
            return cur.rowcount

    # --- İzleme / Okuma ---
    def set_watch_spot(self, title: str, spot: str) -> str:
        t_clean, s_clean = title.strip()[:60], spot.strip()[:80]
        if not t_clean or not s_clean:
            return "Dizi/içerik adı ve kalınan yer gerekli. Örnek: /izleme TBBT S09E04"
        with self.lock:
            self.conn.execute(
                "INSERT INTO watch_progress (title, spot, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(title) DO UPDATE SET spot=excluded.spot, updated_at=excluded.updated_at",
                (t_clean, s_clean, time.time())
            )
            self.conn.commit()
        return f"'{t_clean}' için kalınan yer kaydedildi: {s_clean}"

    def get_watch_spots(self, query: str = "") -> str:
        q = tr_lower(query.strip())
        with self.lock:
            rows = self.conn.execute("SELECT title, spot FROM watch_progress ORDER BY updated_at DESC LIMIT 20").fetchall()
        filtered = [r for r in rows if not q or q in tr_lower(f"{r[0]} {r[1]}")]
        return "\n".join(f"- {r[0]}: {r[1]}" for r in filtered) if filtered else "Kayıtlı izleme/okuma konumu yok."

    # --- Sohbet Bölmeleri ---
    def create_session(self, title: str = "", grp: str = "Genel") -> int:
        t = title.strip() or f"Sohbet ({datetime.now(TR_TZ).strftime('%d.%m %H:%M')})"
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO sessions (title, grp, updated_at) VALUES (?, ?, ?)",
                (t, grp or "Genel", time.time())
            )
            self.conn.commit()
            self.current_session_id = cur.lastrowid
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return self.current_session_id

    def rename_session(self, sid: int, new_title: str) -> bool:
        clean = new_title.strip()[:40]
        if not clean:
            return False
        grp = detect_session_group(clean)
        with self.lock:
            self.conn.execute("UPDATE sessions SET title = ?, grp = ? WHERE id = ?", (clean, grp, int(sid)))
            self.conn.commit()
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return True

    def set_session_group(self, sid: int, new_grp: str) -> bool:
        g = new_grp.strip()[:30]
        if not g:
            return False
        with self.lock:
            self.conn.execute("UPDATE sessions SET grp = ? WHERE id = ?", (g, int(sid)))
            self.conn.commit()
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return True

    def toggle_pin_session(self, sid: int) -> bool:
        with self.lock:
            row = self.conn.execute("SELECT COALESCE(pinned, 0) FROM sessions WHERE id = ?", (int(sid),)).fetchone()
            if not row:
                return False
            nv = 0 if row[0] else 1
            self.conn.execute("UPDATE sessions SET pinned = ? WHERE id = ?", (nv, int(sid)))
            self.conn.commit()
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return bool(nv)

    def cleanup_empty_sessions(self, keep_current: bool = False) -> int:
        with self.lock:
            if keep_current:
                cur = self.conn.execute(
                    "DELETE FROM sessions WHERE id != ? AND id NOT IN "
                    "(SELECT DISTINCT session_id FROM messages WHERE session_id IS NOT NULL)",
                    (self.current_session_id,)
                )
            else:
                cur = self.conn.execute(
                    "DELETE FROM sessions WHERE id NOT IN "
                    "(SELECT DISTINCT session_id FROM messages WHERE session_id IS NOT NULL)"
                )
            self.conn.commit()
            removed = cur.rowcount
        if removed > 0:
            set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return removed

    def delete_session(self, sid: int) -> bool:
        target = int(sid)
        with self.lock:
            rows = self.conn.execute("SELECT id FROM sessions ORDER BY id DESC").fetchall()
            if len(rows) <= 1:
                return False
            self.conn.execute("DELETE FROM messages WHERE session_id = ?", (target,))
            self.conn.execute("DELETE FROM sessions WHERE id = ?", (target,))
            if self.current_session_id == target:
                nxt = self.conn.execute("SELECT id FROM sessions ORDER BY updated_at DESC LIMIT 1").fetchone()
                if nxt:
                    self.current_session_id = nxt[0]
            self.conn.commit()
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return True

    def list_sessions(self, limit: int = 25) -> List[dict]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, title, grp, COALESCE(pinned, 0), updated_at FROM sessions "
                "ORDER BY COALESCE(pinned, 0) DESC, updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"id": r[0], "title": r[1], "group": r[2] or "Genel", "pinned": bool(r[3]), "active": r[0] == self.current_session_id} for r in rows]

    def switch_session(self, sid: int) -> bool:
        with self.lock:
            if not self.conn.execute("SELECT id FROM sessions WHERE id = ?", (int(sid),)).fetchone():
                return False
            self.current_session_id = int(sid)
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return True

    @staticmethod
    def _fts_safe_query(raw_q: str) -> str:
        toks = re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+", raw_q or "")
        return " AND ".join(f'"{t}"*' for t in toks[:8])

    def search_messages(self, query: str, limit: int = 15) -> List[dict]:
        q_clean = (query or "").strip()
        if not q_clean:
            return []
        with self.lock:
            if self.has_fts5:
                fq = self._fts_safe_query(q_clean)
                if fq:
                    try:
                        rows = self.conn.execute(
                            "SELECT m.session_id, s.title, m.role, m.text FROM messages_fts f "
                            "JOIN messages m ON m.id = f.rowid "
                            "JOIN sessions s ON s.id = m.session_id "
                            "WHERE messages_fts MATCH ? ORDER BY m.id DESC LIMIT ?",
                            (fq, limit)
                        ).fetchall()
                        if rows:
                            return [{"session_id": r[0], "title": r[1], "role": r[2], "text": r[3]} for r in rows]
                    except sqlite3.OperationalError:
                        pass
            rows = self.conn.execute(
                "SELECT m.session_id, s.title, m.role, m.text FROM messages m "
                "JOIN sessions s ON s.id = m.session_id "
                "WHERE m.text LIKE ? ORDER BY m.id DESC LIMIT ?",
                (f"%{q_clean}%", limit)
            ).fetchall()
        return [{"session_id": r[0], "title": r[1], "role": r[2], "text": r[3]} for r in rows]

    def add_message(self, role: str, text: str, compress_cb=None):
        if get_state("privacy_mode") or not (text or "").strip():
            return
        now = time.time()
        clean = mask_sensitive_text(text.strip())
        should_compress = False
        with self.lock:
            sid = self.current_session_id
            self.conn.execute(
                "INSERT INTO messages (session_id, role, text, timestamp) VALUES (?, ?, ?, ?)",
                (sid, role, clean, now)
            )
            self.conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, sid))
            cnt = self.conn.execute("SELECT COUNT(*) FROM messages WHERE session_id = ?", (sid,)).fetchone()[0]
            if cnt == 1 and role == "user":
                auto_t = " ".join(clean.split()[:4])[:32]
                grp = detect_session_group(clean)
                self.conn.execute("UPDATE sessions SET title = ?, grp = ? WHERE id = ?", (auto_t, grp, sid))
            self.conn.commit()
            if compress_cb and cnt > 22 and cnt % 8 == 0 and sid not in self._compressing_sessions:
                self._compressing_sessions.add(sid)
                should_compress = True
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        if should_compress and compress_cb:
            threading.Thread(target=self._compress_rolling_context, args=(sid, compress_cb), daemon=True).start()

    def _compress_rolling_context(self, sid: int, summarize_fn):
        try:
            with self.lock:
                rows = self.conn.execute(
                    "SELECT id, role, text FROM messages WHERE session_id = ? ORDER BY id ASC", (sid,)
                ).fetchall()
                if len(rows) <= 18:
                    return
                to_summarize = rows[:-10]
                old_sum_row = self.conn.execute("SELECT summary FROM sessions WHERE id = ?", (sid,)).fetchone()
                old_sum = (old_sum_row[0] if old_sum_row else "") or ""
            transcript = "\n".join(f"{r[1]}: {r[2][:200]}" for r in to_summarize)
            resp = summarize_fn(
                f"Önceki özet: {old_sum}\nYeni mesajlar:\n{transcript}\nTüm bu geçmişi en fazla 3 cümlede Türkçe özetle."
            )
            if resp:
                with self.lock:
                    self.conn.execute("UPDATE sessions SET summary = ? WHERE id = ?", (resp.strip(), sid))
                    max_id = to_summarize[-1][0]
                    self.conn.execute("DELETE FROM messages WHERE session_id = ? AND id <= ?", (sid, max_id))
                    self.conn.commit()
        except Exception:
            pass
        finally:
            with self.lock:
                self._compressing_sessions.discard(sid)

    def get_context_messages(self, limit: int = 30) -> Tuple[str, List[dict]]:
        with self.lock:
            row = self.conn.execute("SELECT summary FROM sessions WHERE id = ?", (self.current_session_id,)).fetchone()
            summary = row[0] if row else ""
            rows = self.conn.execute(
                "SELECT role, text FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (self.current_session_id, limit)
            ).fetchall()
        return summary, [{"role": r[0], "text": r[1]} for r in reversed(rows)]

    def export_current_session(self) -> str:
        with self.lock:
            title_row = self.conn.execute("SELECT title FROM sessions WHERE id = ?", (self.current_session_id,)).fetchone()
            title = title_row[0] if title_row else "sohbet"
            rows = self.conn.execute(
                "SELECT role, text, timestamp FROM messages WHERE session_id = ? ORDER BY id ASC",
                (self.current_session_id,)
            ).fetchall()
        safe = re.sub(r"[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ_-]+", "_", title)[:30] or "sohbet"
        path = os.path.join(EXPORTS_DIR, f"{safe}_{datetime.now(TR_TZ).strftime('%Y%m%d_%H%M')}.md")
        lines = [f"# {title}\n"]
        for r, t, ts in rows:
            who = "Sen" if r == "user" else ASSISTANT_NAME
            lines.append(f"**{who}** ({datetime.fromtimestamp(ts, TR_TZ).strftime('%H:%M')}): {t}\n")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return path

    # --- Hafıza, Kurallar, Görevler, Hatırlatıcılar ---
    def add_fact(self, fact: str):
        if get_state("privacy_mode") or not (fact or "").strip():
            return
        with self.lock:
            self.conn.execute("INSERT OR REPLACE INTO facts (fact, updated_at) VALUES (?, ?)", (mask_sensitive_text(fact.strip()), time.time()))
            self.conn.commit()

    def delete_fact(self, keyword: str) -> int:
        kw = tr_lower(keyword.strip())
        with self.lock:
            rows = self.conn.execute("SELECT id, fact FROM facts").fetchall()
            ids = [r[0] for r in rows if kw and kw in tr_lower(r[1])]
            for fid in ids:
                self.conn.execute("DELETE FROM facts WHERE id = ?", (fid,))
            self.conn.commit()
        return len(ids)

    def get_facts(self) -> List[str]:
        with self.lock:
            return [r[0] for r in self.conn.execute("SELECT fact FROM facts ORDER BY id DESC LIMIT 25").fetchall()]

    def consolidate_facts_report(self) -> str:
        facts = self.get_facts()
        if len(facts) < 2:
            return "Birleştirilecek yeterli hafıza kaydı yok."
        overlaps = []
        stop = {"ve", "bir", "için", "ile", "ben", "benim", "daha", "çok", "olarak"}
        toks = [
            {w for w in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]{4,}", tr_lower(f)) if w not in stop}
            for f in facts
        ]
        for i in range(len(facts)):
            for j in range(i + 1, len(facts)):
                common = toks[i] & toks[j]
                if len(common) >= 2:
                    overlaps.append(f"- '{facts[i][:45]}' <-> '{facts[j][:45]}' (ortak: {', '.join(sorted(common)[:4])})")
        if not overlaps:
            return f"Hafıza temiz görünüyor ({len(facts)} kayıt, çakışma bulunmadı)."
        return "Birleştirilebilir / Çakışan Hafıza Kayıtları:\n" + "\n".join(overlaps[:10])

    def add_rule(self, rule: str):
        if (rule or "").strip():
            with self.lock:
                self.conn.execute("INSERT OR IGNORE INTO rules (rule) VALUES (?)", (rule.strip(),))
                self.conn.commit()

    def get_rules(self) -> List[str]:
        with self.lock:
            return [r[0] for r in self.conn.execute("SELECT rule FROM rules ORDER BY id ASC").fetchall()]

    def add_task(self, title: str, due: str = "", prio: int = 3):
        if (title or "").strip():
            with self.lock:
                self.conn.execute(
                    "INSERT INTO tasks (title, due_date, priority, done) VALUES (?, ?, ?, 0)",
                    (title.strip(), due.strip() or None, max(1, min(5, int(prio))))
                )
                self.conn.commit()

    def get_tasks(self, include_done_today: bool = False) -> List[dict]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, title, due_date, priority, done, done_at FROM tasks ORDER BY done ASC, priority ASC, id ASC"
            ).fetchall()
        out = []
        today_start = datetime.now(TR_TZ).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        for r in rows:
            if r[4] == 0 or (include_done_today and r[5] and r[5] >= today_start):
                out.append({"id": r[0], "title": r[1], "due_date": r[2], "priority": r[3], "done": bool(r[4])})
        return out

    def complete_task(self, kw_or_id: str) -> str:
        raw = (kw_or_id or "").strip().lstrip("#")
        with self.lock:
            rows = self.conn.execute("SELECT id, title FROM tasks WHERE done = 0").fetchall()
            for tid, title in rows:
                if (raw.isdigit() and tid == int(raw)) or (raw and tr_lower(raw) in tr_lower(title)):
                    self.conn.execute("UPDATE tasks SET done = 1, done_at = ? WHERE id = ?", (time.time(), tid))
                    self.conn.commit()
                    push_undo("task_done", {"id": tid, "title": title})
                    return f"'{title}' tamamlandı."
        return "Eşleşen açık görev bulunamadı."

    def clear_done_tasks(self) -> int:
        with self.lock:
            cur = self.conn.execute("DELETE FROM tasks WHERE done = 1")
            self.conn.commit()
            return cur.rowcount

    def db_stats_summary(self) -> str:
        size_kb = os.path.getsize(self.db_path) / 1024.0 if os.path.exists(self.db_path) else 0.0
        with self.lock:
            s_cnt = self.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            m_cnt = self.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            t_cnt = self.conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 0").fetchone()[0]
            f_cnt = self.conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
            srs_cnt = self.conn.execute("SELECT COUNT(*) FROM srs_cards").fetchone()[0]
        return f"Veritabanı: {size_kb:.1f} KB (FTS5:{'OK' if self.has_fts5 else 'Yok'}) | Sohbet: {s_cnt}, Mesaj: {m_cnt}, Açık Görev: {t_cnt}, Hafıza: {f_cnt}, SRS Kart: {srs_cnt}."

    def add_reminder(self, msg: str, trigger_at: float, recurrence: str = "none") -> int:
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO reminders (message, trigger_at, recurrence, triggered) VALUES (?, ?, ?, 0)",
                (msg.strip(), trigger_at, recurrence)
            )
            self.conn.commit()
            rid = cur.lastrowid
        from settings import reminder_wakeup_event
        reminder_wakeup_event.set()
        return rid

    def get_pending_reminders(self) -> List[dict]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, message, trigger_at, recurrence FROM reminders WHERE triggered = 0 ORDER BY trigger_at ASC"
            ).fetchall()
        return [{"id": r[0], "message": r[1], "trigger_at": r[2], "recurrence": r[3]} for r in rows]

    def cancel_reminder(self, rid: int) -> bool:
        with self.lock:
            cur = self.conn.execute("UPDATE reminders SET triggered = 1 WHERE id = ? AND triggered = 0", (int(rid),))
            self.conn.commit()
            return cur.rowcount > 0

    def trigger_or_snooze_reminder(self, rid: int, snooze_min: int = 0) -> bool:
        with self.lock:
            row = self.conn.execute("SELECT message, trigger_at, recurrence FROM reminders WHERE id = ?", (int(rid),)).fetchone()
            if not row:
                return False
            if snooze_min > 0:
                self.conn.execute("UPDATE reminders SET trigger_at = ?, triggered = 0 WHERE id = ?", (time.time() + snooze_min * 60, int(rid)))
            else:
                self.conn.execute("UPDATE reminders SET triggered = 1 WHERE id = ?", (int(rid),))
                if row[2] in ("daily", "weekly"):
                    step = 86400 if row[2] == "daily" else 7 * 86400
                    self.conn.execute(
                        "INSERT INTO reminders (message, trigger_at, recurrence, triggered) VALUES (?, ?, ?, 0)",
                        (row[0], row[1] + step, row[2])
                    )
            self.conn.commit()
            return True

    # --- Ders, Sınav & Zayıf Konu Önceliklendirici ---
    def log_study(self, subject: str, minutes: int):
        if minutes > 0:
            with self.lock:
                self.conn.execute("INSERT INTO study_logs (subject, minutes, timestamp) VALUES (?, ?, ?)",
                                  (subject.strip() or "Genel", int(minutes), time.time()))
                self.conn.commit()

    def get_study_summary(self, days: int = 7) -> str:
        target_min = int(get_state("weekly_target_min") or WEEKLY_STUDY_TARGET_MIN)
        cutoff = time.time() - max(1, days) * 86400
        with self.lock:
            rows = self.conn.execute(
                "SELECT subject, SUM(minutes) FROM study_logs WHERE timestamp >= ? GROUP BY subject ORDER BY SUM(minutes) DESC",
                (cutoff,)
            ).fetchall()
        if not rows:
            return f"Son {days} günde çalışma kaydı yok. Hedef: {target_min} dk."
        tot = sum(r[1] for r in rows)
        pct = (tot / target_min * 100.0) if (days == 7 and target_min > 0) else 0.0
        det = ", ".join(f"{r[0]}: {r[1]} dk" for r in rows)
        goal_str = f" | Haftalık hedef %{pct:.0f} ({tot}/{target_min} dk)" if days == 7 else ""
        return f"Son {days} günde toplam {tot} dk ({tot / 60:.1f} saat) çalıştın{goal_str}. Dağılım: {det}."

    def add_exam(self, exam_type: str, subject: str, correct: int, wrong: int, target_net: float = 0.0) -> float:
        net = round(float(correct) - float(wrong) / 4.0, 2)
        with self.lock:
            if target_net <= 0:
                prev = self.conn.execute(
                    "SELECT target_net FROM exam_scores WHERE exam_type = ? AND subject = ? AND target_net > 0 ORDER BY id DESC LIMIT 1",
                    (exam_type.upper(), subject.strip())
                ).fetchone()
                if prev:
                    target_net = float(prev[0])
            self.conn.execute(
                "INSERT INTO exam_scores (exam_type, subject, correct, wrong, net, target_net, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (exam_type.upper(), subject.strip(), int(correct), int(wrong), net, float(target_net), time.time())
            )
            self.conn.commit()
        return net

    def get_exam_chart_data(self, limit: int = 12) -> List[Dict[str, Any]]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT exam_type, subject, net, timestamp FROM exam_scores ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        out = []
        for et, sb, nt, ts in reversed(rows):
            out.append({
                "label": f"{et} {sb[:6]}",
                "date": datetime.fromtimestamp(ts, TR_TZ).strftime("%d.%m"),
                "net": round(float(nt), 2),
            })
        return out

    def analyze_exams(self, exam_type: str = "") -> str:
        with self.lock:
            if exam_type.strip():
                rows = self.conn.execute(
                    "SELECT exam_type, subject, net, target_net FROM exam_scores WHERE exam_type = ? ORDER BY id DESC LIMIT 20",
                    (exam_type.upper(),)
                ).fetchall()
            else:
                rows = self.conn.execute("SELECT exam_type, subject, net, target_net FROM exam_scores ORDER BY id DESC LIMIT 20").fetchall()
        if not rows:
            return "Henüz kayıtlı deneme neti yok."
        by_subj: Dict[str, List[Tuple[float, float]]] = {}
        for et, sb, nt, tgt in reversed(rows):
            by_subj.setdefault(f"{et} {sb}", []).append((nt, tgt))
        report = []
        for k, pairs in by_subj.items():
            vals = [p[0] for p in pairs]
            last_tgt = pairs[-1][1]
            avg = sum(vals) / len(vals)
            trend = f" ({vals[-1] - vals[-2]:+.2f} son değişim)" if len(vals) >= 2 else ""
            tgt_str = f" | Hedef {last_tgt:.2f} (fark {vals[-1] - last_tgt:+.2f})" if last_tgt > 0 else ""
            report.append(f"{k}: Son {vals[-1]} net | Ort {avg:.2f}{trend}{tgt_str}")
        return " | ".join(report)

    def set_topic_status(self, exam_type: str, subject: str, topic: str, done: bool = True) -> str:
        clean_t = topic.strip()
        if not clean_t:
            return "Konu adı boş olamaz."
        with self.lock:
            self.conn.execute(
                "INSERT INTO topic_progress (exam_type, subject, topic, done) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(topic) DO UPDATE SET exam_type=excluded.exam_type, subject=excluded.subject, done=excluded.done",
                (exam_type.upper() or "TYT", subject.strip() or "Genel", clean_t, 1 if done else 0)
            )
            self.conn.commit()
        return f"{clean_t} -> {'Tamamlandı' if done else 'Açık'}."

    def topic_progress_summary(self) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT done FROM topic_progress").fetchall()
        if not rows:
            return "Henüz konu takip kaydı yok."
        done_cnt = sum(1 for r in rows if r[0] == 1)
        return f"Konu ilerlemesi: {done_cnt}/{len(rows)} konu tamamlandı (%{done_cnt / len(rows) * 100.0:.1f})."

    def add_mistake(self, subject: str, topic: str, reason: str, note: str = "") -> str:
        with self.lock:
            self.conn.execute(
                "INSERT INTO mistake_log (subject, topic, reason, note, timestamp) VALUES (?, ?, ?, ?, ?)",
                (subject.strip() or "Genel", topic.strip() or "Genel", reason.strip() or "dikkat", note.strip(), time.time())
            )
            self.conn.commit()
        self.add_srs_card(
            front=f"[{subject}] {topic} ({reason}) — Bu hatayı neden yaptın?",
            back=note.strip() or f"{subject} / {topic} konusunu tekrar et.",
            topic=subject.strip() or "Genel",
        )
        return f"Hatalı soru kaydedildi ve SM-2 tekrar kuyruğuna eklendi ({subject} - {topic} / {reason})."

    def list_mistakes(self, keyword: str = "") -> str:
        kw = tr_lower(keyword.strip())
        with self.lock:
            rows = self.conn.execute("SELECT subject, topic, reason, note FROM mistake_log ORDER BY id DESC LIMIT 20").fetchall()
        filtered = [r for r in rows if not kw or kw in tr_lower(f"{r[0]} {r[1]} {r[2]} {r[3]}")]
        return "\n".join(f"- [{r[0]}] {r[1]} ({r[2]}): {r[3]}" for r in filtered) if filtered else "Kayıtlı hatalı soru bulunamadı."

    def get_weak_topics_list(self, limit: int = 3) -> List[Dict[str, Any]]:
        scores: Dict[str, Dict[str, Any]] = {}
        with self.lock:
            m_rows = self.conn.execute("SELECT subject, topic FROM mistake_log").fetchall()
            t_rows = self.conn.execute("SELECT subject, topic, done FROM topic_progress WHERE done = 0").fetchall()
            e_rows = self.conn.execute("SELECT subject, net, target_net FROM exam_scores WHERE target_net > 0").fetchall()
        for sb, tp in m_rows:
            k = f"{sb} — {tp}"
            scores.setdefault(k, {"topic": k, "score": 0, "reason": "Hatalı soru"})["score"] += 3
        for sb, tp, _ in t_rows:
            k = f"{sb} — {tp}"
            scores.setdefault(k, {"topic": k, "score": 0, "reason": "Bitmemiş konu"})["score"] += 2
        for sb, nt, tgt in e_rows:
            if float(nt) < float(tgt):
                gap = round(float(tgt) - float(nt), 1)
                k = f"{sb} (Hedef altı -{gap})"
                scores.setdefault(k, {"topic": k, "score": 0, "reason": "Net açığı"})["score"] += gap
        ranked = sorted(scores.values(), key=lambda x: x["score"], reverse=True)
        return ranked[:limit]

    def get_weak_topics_report(self) -> str:
        items = self.get_weak_topics_list(5)
        if not items:
            return "Öncelikli eksik konu verisi henüz yok (deneme, konu veya hatalı soru ekle)."
        return "En Çok Öncelik Gerektiren Konular:\n" + "\n".join(
            f"{i+1}. {it['topic']} ({it['reason']}, öncelik puanı: {it['score']})" for i, it in enumerate(items)
        )

    # --- SM-2 Aralıklı Tekrar (Spaced Repetition) ---
    def add_srs_card(self, front: str, back: str, topic: str = "Genel") -> str:
        f_clean, b_clean = (front or "").strip(), (back or "").strip()
        if not f_clean or not b_clean:
            return "Kullanım: /tekrar ekle <soru> | <cevap> [| konu]"
        now = time.time()
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO srs_cards (front, back, topic, reps, interval_days, ease, due_ts, created_at) "
                "VALUES (?, ?, ?, 0, 1, 2.5, ?, ?)",
                (f_clean, b_clean, (topic or "Genel").strip(), now, now)
            )
            self.conn.commit()
            cid = cur.lastrowid
        return f"Tekrar kartı #{cid} eklendi ({topic})."

    def due_srs_cards(self, limit: int = 10) -> List[Dict[str, Any]]:
        now = time.time()
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, front, back, topic, reps, interval_days, ease FROM srs_cards "
                "WHERE due_ts <= ? ORDER BY due_ts ASC LIMIT ?", (now, limit)
            ).fetchall()
        return [
            {"id": r[0], "front": r[1], "back": r[2], "topic": r[3], "reps": r[4], "interval_days": r[5], "ease": round(r[6], 2)}
            for r in rows
        ]

    def review_srs_card(self, card_id: int, quality: int) -> str:
        q = max(0, min(5, int(quality)))
        with self.lock:
            row = self.conn.execute(
                "SELECT reps, interval_days, ease FROM srs_cards WHERE id = ?", (int(card_id),)
            ).fetchone()
            if not row:
                return f"Kart #{card_id} bulunamadı."
            reps, interval, ease = int(row[0]), int(row[1]), float(row[2])
            if q < 3:
                reps = 0
                interval = 1
            else:
                if reps == 0:
                    interval = 1
                elif reps == 1:
                    interval = 6
                else:
                    interval = max(1, int(round(interval * ease)))
                reps += 1
            ease = max(1.3, ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
            due_ts = time.time() + interval * 86400
            self.conn.execute(
                "UPDATE srs_cards SET reps = ?, interval_days = ?, ease = ?, due_ts = ? WHERE id = ?",
                (reps, interval, ease, due_ts, int(card_id))
            )
            self.conn.commit()
        return f"Kart #{card_id} güncellendi: {interval} gün sonra tekrar sorulacak (kolaylık: {ease:.2f})."

    # --- Alışkanlıklar & Heatmap ---
    def check_in_habit(self, name: str) -> str:
        h = tr_lower((name or "").strip())
        if not h:
            return self.list_habits()
        today_s = datetime.now(TR_TZ).strftime("%Y-%m-%d")
        yest_s = (datetime.now(TR_TZ) - timedelta(days=1)).strftime("%Y-%m-%d")
        with self.lock:
            row = self.conn.execute("SELECT streak, last_day FROM habits WHERE name = ?", (h,)).fetchone()
            self.conn.execute("INSERT OR IGNORE INTO habit_logs (day_str, name) VALUES (?, ?)", (today_s, h))
            if not row:
                self.conn.execute("INSERT INTO habits (name, streak, last_day) VALUES (?, 1, ?)", (h, today_s))
                self.conn.commit()
                return f"Alışkanlık '{h}' eklendi: 1 gün seri."
            streak, last_day = int(row[0] or 0), row[1] or ""
            if last_day == today_s:
                self.conn.commit()
                return f"'{h}' bugün zaten işaretlendi ({streak} gün seri)."
            new_s = (streak + 1) if last_day == yest_s else 1
            self.conn.execute("UPDATE habits SET streak = ?, last_day = ? WHERE name = ?", (new_s, today_s, h))
            self.conn.commit()
        return f"Alışkanlık '{h}': {new_s} gün seri ({today_s})."

    def get_habits_list(self) -> List[Dict[str, Any]]:
        today_s = datetime.now(TR_TZ).strftime("%Y-%m-%d")
        with self.lock:
            rows = self.conn.execute("SELECT name, streak, last_day FROM habits ORDER BY name ASC").fetchall()
        return [{"name": r[0], "streak": r[1], "last_day": r[2], "done_today": (r[2] == today_s)} for r in rows]

    def list_habits(self) -> str:
        rows = self.get_habits_list()
        if not rows:
            return "Kayıtlı alışkanlık yok. Kullanım: /aliskanlik <ad>"
        return "\n".join(f"- [{'✓' if r['done_today'] else ' '}] {r['name']}: {r['streak']} gün seri (son: {r['last_day'] or '-'})" for r in rows)

    def get_heatmap_data(self, days: int = 84) -> List[Dict[str, Any]]:
        today_d = datetime.now(TR_TZ).date()
        start_d = today_d - timedelta(days=days - 1)
        study_by_day: Dict[str, int] = {}
        habit_by_day: Dict[str, int] = {}
        cutoff_ts = datetime.combine(start_d, datetime.min.time(), tzinfo=TR_TZ).timestamp()
        with self.lock:
            for mins, ts in self.conn.execute("SELECT minutes, timestamp FROM study_logs WHERE timestamp >= ?", (cutoff_ts,)).fetchall():
                ds = datetime.fromtimestamp(ts, TR_TZ).strftime("%Y-%m-%d")
                study_by_day[ds] = study_by_day.get(ds, 0) + int(mins)
            for ds, cnt in self.conn.execute("SELECT day_str, COUNT(*) FROM habit_logs WHERE day_str >= ? GROUP BY day_str", (start_d.strftime("%Y-%m-%d"),)).fetchall():
                habit_by_day[ds] = int(cnt)
        out = []
        for i in range(days):
            d = start_d + timedelta(days=i)
            ds = d.strftime("%Y-%m-%d")
            s_min = study_by_day.get(ds, 0)
            h_cnt = habit_by_day.get(ds, 0)
            score = min(4, int((s_min / 45.0) + h_cnt))
            if s_min == 0 and h_cnt == 0:
                score = 0
            elif score == 0:
                score = 1
            out.append({"date": ds, "minutes": s_min, "habits": h_cnt, "level": score})
        return out

    # --- Harcama & Aylık Bütçe %80 Uyarısı ---
    def add_expense(self, amount: float, category: str, note: str = "") -> str:
        cat = category.strip() or "genel"
        month_start = datetime.now(TR_TZ).replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp()
        with self.lock:
            self.conn.execute("INSERT INTO expenses (amount, category, note, timestamp) VALUES (?, ?, ?, ?)",
                              (float(amount), cat, note.strip(), time.time()))
            self.conn.commit()
            cat_tot = self.conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE LOWER(category) = LOWER(?)", (cat,)
            ).fetchone()[0]
            month_tot = float(self.conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE timestamp >= ?", (month_start,)
            ).fetchone()[0])
        # v35.10: push_ui_alert ve get_state lock dışında çağrılır.
        limit_tl = float(get_state("monthly_budget_tl") or DEFAULT_MONTHLY_BUDGET_TL)
        warn = ""
        if limit_tl > 0 and month_tot >= limit_tl * 0.8:
            pct = month_tot / limit_tl * 100.0
            warn = f" | UYARI: Aylık bütçenin %{pct:.0f}'ine ulaştın ({month_tot:.0f}/{limit_tl:.0f} TL)!"
            push_ui_alert(f"Bütçe uyarısı: Bu ay {month_tot:.0f}/{limit_tl:.0f} TL (%{pct:.0f}).")
        return f"Harcama kaydedildi: {float(amount):.2f} TL ({cat}) | Kategori toplamı: {float(cat_tot):.2f} TL.{warn}"

    def budget_data(self, days: int = 30) -> Dict[str, Any]:
        cutoff = time.time() - max(1, days) * 86400
        with self.lock:
            rows = self.conn.execute(
                "SELECT category, SUM(amount) FROM expenses WHERE timestamp >= ? GROUP BY category ORDER BY SUM(amount) DESC",
                (cutoff,)
            ).fetchall()
        tot = sum(float(r[1]) for r in rows)
        limit_tl = float(get_state("monthly_budget_tl") or DEFAULT_MONTHLY_BUDGET_TL)
        pct = min(100.0, (tot / limit_tl * 100.0)) if limit_tl > 0 else 0.0
        return {"total": round(tot, 2), "limit": limit_tl, "pct": round(pct, 1), "categories": [{"cat": r[0], "amount": round(float(r[1]), 2)} for r in rows]}

    def budget_summary(self, days: int = 30) -> str:
        bd = self.budget_data(days)
        if not bd["categories"]:
            return f"Son {days} günde harcama kaydı yok (Aylık limit: {bd['limit']:.0f} TL)."
        return f"Son {days} gün toplam: {bd['total']:.2f}/{bd['limit']:.0f} TL (%{bd['pct']:.0f}) | " + ", ".join(
            f"{c['cat']}: {c['amount']:.2f} TL" for c in bd["categories"]
        )

    # --- Fatura / Garanti / Bakım Takipçisi ---
    def bill_op(self, action: str = "list", name: str = "", due_date: str = "", kind: str = "fatura", amount: float = 0.0, note: str = "") -> str:
        act = tr_lower((action or "list").strip())
        with self.lock:
            if act in ("ekle", "add"):
                try:
                    datetime.strptime(due_date.strip(), "%Y-%m-%d")
                except ValueError:
                    return "Tarih YYYY-AA-GG olmalı (ör. /fatura ekle Elektrik 2026-12-25 450)."
                cur = self.conn.execute(
                    "INSERT INTO bill_reminders (name, kind, due_date, amount, note, done, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
                    (name.strip(), kind.strip() or "fatura", due_date.strip(), float(amount or 0), note.strip(), time.time())
                )
                self.conn.commit()
                return f"#{cur.lastrowid} {kind} kaydı eklendi: {name.strip()} ({due_date.strip()})"
            if act in ("tamam", "done", "odendi", "ödendi") and name.strip().lstrip("#").isdigit():
                bid = int(name.strip().lstrip("#"))
                cur = self.conn.execute("UPDATE bill_reminders SET done = 1 WHERE id = ?", (bid,))
                self.conn.commit()
                return f"Kayıt #{bid} tamamlandı." if cur.rowcount else f"#{bid} bulunamadı."
            rows = self.conn.execute(
                "SELECT id, name, kind, due_date, amount, note FROM bill_reminders WHERE done = 0 ORDER BY due_date ASC"
            ).fetchall()
        if not rows:
            return "Yaklaşan fatura/garanti/bakım kaydı yok."
        today_d = datetime.now(TR_TZ).date()
        parts = []
        for bid, nm, kd, dd, amt, nt in rows:
            try:
                rem = (datetime.strptime(dd, "%Y-%m-%d").date() - today_d).days
                rem_s = f"{rem}g" if rem >= 0 else f"GEÇTİ({abs(rem)}g)"
            except ValueError:
                rem_s = dd
            amt_s = f" {amt:.0f} TL" if amt else ""
            parts.append(f"#{bid} [{kd}] {nm}{amt_s} — {dd} ({rem_s})")
        return "Fatura/Garanti/Bakım:\n" + "\n".join(parts)

    def get_upcoming_bills(self, within_days: int = 3) -> List[Dict[str, Any]]:
        today_d = datetime.now(TR_TZ).date()
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, name, kind, due_date, amount FROM bill_reminders WHERE done = 0 ORDER BY due_date ASC"
            ).fetchall()
        out = []
        for bid, nm, kd, dd, amt in rows:
            try:
                rem = (datetime.strptime(dd, "%Y-%m-%d").date() - today_d).days
            except ValueError:
                continue
            if rem <= within_days:
                out.append({"id": bid, "name": nm, "kind": kd, "due_date": dd, "amount": amt, "days_left": rem})
        return out

    # --- Gün Sonu Yansıtması ---
    def save_reflection(self, best_moment: str, tomorrow_first: str) -> str:
        day_s = datetime.now(TR_TZ).strftime("%Y-%m-%d")
        with self.lock:
            self.conn.execute(
                "INSERT INTO daily_reflections (day_str, best_moment, tomorrow_first, updated_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(day_str) DO UPDATE SET best_moment=excluded.best_moment, tomorrow_first=excluded.tomorrow_first, updated_at=excluded.updated_at",
                (day_s, best_moment.strip(), tomorrow_first.strip(), time.time())
            )
            self.conn.commit()
        fp = os.path.join(LOGS_DIR, f"{day_s}.md")
        with open(fp, "a", encoding="utf-8") as f:
            f.write(f"\n## Gün Sonu Yansıtması ({datetime.now(TR_TZ).strftime('%H:%M')})\n")
            f.write(f"- **Bugünün öne çıkanı:** {best_moment.strip()}\n")
            f.write(f"- **Yarın ilk iş:** {tomorrow_first.strip()}\n")
        return f"Gün sonu yansıtman kaydedildi ({fp})."

    # --- Haftalık Otomatik Rapor ---
    def generate_weekly_report(self) -> str:
        now = datetime.now(TR_TZ)
        day_s = now.strftime("%Y-%m-%d")
        fp = os.path.join(LOGS_DIR, f"haftalik_rapor_{day_s}.md")
        cutoff = time.time() - 7 * 86400
        with self.lock:
            done_tasks = self.conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 1 AND done_at >= ?", (cutoff,)).fetchone()[0]
            open_tasks = self.conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 0").fetchone()[0]
        lines = [
            f"# Haftalık Özet Raporu — {day_s}\n",
            f"- **Çalışma:** {self.get_study_summary(7)}",
            f"- **Görevler:** Son 7 günde {done_tasks} tamamlandı, {open_tasks} açık.",
            f"- **Denemeler:** {self.analyze_exams()}",
            f"- **Bütçe:** {self.budget_summary(7)}",
            f"- **Alışkanlıklar:**\n{self.list_habits()}",
            f"- **Öncelikli Konular:**\n{self.get_weak_topics_report()}",
            f"- **Ruh Hali:** {self.get_mood_heatmap()}",
        ]
        txt = "\n".join(lines) + "\n"
        with open(fp, "w", encoding="utf-8") as f:
            f.write(txt)
        return f"Haftalık rapor oluşturuldu: {fp}\n\n{txt[:600]}"

    # --- Şifreli Yedek Zip & Bulut Senkron ---
    def export_encrypted_backup_zip(self, password: str = "", cloud_dir: str = "") -> str:
        ts = datetime.now(TR_TZ).strftime("%Y%m%d_%H%M%S")
        zip_path = os.path.join(BACKUP_DIR, f"jarvis_paket_{ts}.zip")
        snap_db = os.path.join(BACKUP_DIR, f"_snap_{ts}.db")
        try:
            with self.lock:
                dst = sqlite3.connect(snap_db)
                try:
                    self.conn.backup(dst, pages=64)
                    dst.commit()
                finally:
                    dst.close()
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.write(snap_db, arcname=os.path.basename(self.db_path))
                for extra in (QUICK_NOTES_FILE, SETTINGS_FILE):
                    if os.path.exists(extra):
                        zf.write(extra, arcname=os.path.basename(extra))
        finally:
            if os.path.exists(snap_db):
                try:
                    os.remove(snap_db)
                except OSError:
                    pass
        final_path = zip_path
        if password.strip():
            enc_path = zip_path + ".jenc"
            try:
                with open(zip_path, "rb") as f:
                    raw = f.read()
                enc = encrypt_bytes_with_password(raw, password.strip())
                with open(enc_path, "wb") as f:
                    f.write(enc)
                final_path = enc_path
            finally:
                # Şifreleme başarılı ya da başarısız olsun düz zip dosyasını geride bırakma
                if os.path.exists(zip_path):
                    try:
                        os.remove(zip_path)
                    except OSError:
                        pass
        target_cloud = (cloud_dir or str(get_state("backup_cloud_dir") or "")).strip()
        cloud_note = ""
        if target_cloud and os.path.isdir(target_cloud):
            shutil.copy2(final_path, os.path.join(target_cloud, os.path.basename(final_path)))
            cloud_note = f" | Bulut klasörüne kopyalandı: {target_cloud}"
        return f"Yedek paketi oluşturuldu: {final_path}{cloud_note}"

    # --- Diğer Bilişsel Modül Metotları ---
    def add_countdown(self, name: str, date_str: str) -> str:
        try:
            dt_obj = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
        except ValueError:
            return "Tarih YYYY-AA-GG olmalı."
        with self.lock:
            self.conn.execute("INSERT INTO countdowns (name, target_date) VALUES (?, ?)", (name.strip(), date_str.strip()))
            self.conn.commit()
        return f"Geri sayım '{name.strip()}' ({date_str.strip()}) eklendi: {(dt_obj - datetime.now(TR_TZ).date()).days} gün kaldı."

    def list_countdowns(self) -> str:
        today_d = datetime.now(TR_TZ).date()
        with self.lock:
            rows = self.conn.execute("SELECT name, target_date FROM countdowns ORDER BY target_date ASC").fetchall()
        if not rows:
            return "Kayıtlı kişisel geri sayım yok."
        out = []
        for nm, ds in rows:
            try:
                out.append(f"- {nm} ({ds}): {(datetime.strptime(ds, '%Y-%m-%d').date() - today_d).days} gün")
            except ValueError:
                out.append(f"- {nm} ({ds})")
        return "\n".join(out)

    def log_decision(self, title: str, reason: str = "") -> str:
        with self.lock:
            self.conn.execute("INSERT INTO decisions (title, reason, created_at) VALUES (?, ?, ?)", (title.strip(), reason.strip(), time.time()))
            self.conn.commit()
        return f"Karar kaydedildi: {title.strip()}"

    def list_decisions(self) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT id, title, reason, status FROM decisions ORDER BY id DESC LIMIT 12").fetchall()
        return "Kararlar: " + " | ".join(f"#{r[0]} {r[1]} ({r[2] or r[3]})" for r in rows) if rows else "Karar günlüğü boş. Kullanım: /karar <karar> | <gerekçe>"

    def log_mood(self, score: int, note: str = "") -> str:
        sc = max(1, min(10, int(score)))
        day = datetime.now(TR_TZ).strftime("%Y-%m-%d")
        with self.lock:
            self.conn.execute(
                "INSERT INTO mood_logs (day_str, score, note, updated_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(day_str) DO UPDATE SET score=excluded.score, note=excluded.note, updated_at=excluded.updated_at",
                (day, sc, note.strip(), time.time())
            )
            self.conn.commit()
        return f"Ruh hali {sc}/10 kaydedildi ({day})."

    def get_mood_heatmap(self) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT day_str, score FROM mood_logs ORDER BY day_str DESC LIMIT 14").fetchall()
        if not rows:
            return "Ruh hali kaydı yok. Kullanım: /ruh_hali <1-10> [not]"
        avg = sum(r[1] for r in rows) / len(rows)
        return f"Ortalama ruh hali: {avg:.1f}/10 ({len(rows)} gün) | " + " | ".join(f"{r[0][5:]}:{r[1]}/10" for r in reversed(rows))

    def add_zettel(self, title: str, content: str, tags: str = "") -> str:
        now = time.time()
        with self.lock:
            self.conn.execute("INSERT INTO zettel_notes (title, content, tags, last_opened, created_at) VALUES (?, ?, ?, ?, ?)",
                              (title.strip(), content.strip(), tags.strip(), now, now))
            self.conn.commit()
        return f"Zettelkasten notu eklendi: {title.strip()}"

    def revive_zettel(self) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT id, title, content FROM zettel_notes ORDER BY last_opened ASC LIMIT 5").fetchall()
        if not rows:
            return "Kayıtlı Zettelkasten fikir notu yok."
        pick = random.choice(rows)
        return f"Fikir Notu #{pick[0]} -> {pick[1]}: {pick[2]}"

    def manage_anti_todo(self, action: str = "list", habit: str = "") -> str:
        act = tr_lower(action.strip())
        with self.lock:
            if act == "add" and habit.strip():
                self.conn.execute("INSERT OR IGNORE INTO anti_todo (habit, violations, created_at) VALUES (?, 0, ?)", (habit.strip(), time.time()))
                self.conn.commit()
                return f"Yapma listesine eklendi: {habit.strip()}"
            if act == "fail" and habit.strip():
                cur = self.conn.execute("UPDATE anti_todo SET violations = violations + 1 WHERE LOWER(habit) LIKE LOWER(?)", (f"%{habit.strip()}%",))
                self.conn.commit()
                return f"'{habit.strip()}' ihlali işlendi." if cur.rowcount else "Eşleşen kayıt yok."
            rows = self.conn.execute("SELECT habit, violations FROM anti_todo ORDER BY id ASC").fetchall()
        return "Yapma Listesi: " + " | ".join(f"{r[0]} ({r[1]} ihlal)" for r in rows) if rows else "Yapma listesi boş."

    def add_expiring_note(self, content: str, days: int = 7) -> str:
        exp = time.time() + max(1, int(days)) * 86400
        with self.lock:
            self.conn.execute("DELETE FROM expiring_notes WHERE expires_at <= ?", (time.time(),))
            self.conn.execute("INSERT INTO expiring_notes (content, expires_at, created_at) VALUES (?, ?, ?)", (content.strip(), exp, time.time()))
            self.conn.commit()
        return f"Süreli not ({days} gün) eklendi."

    def list_expiring_notes(self) -> str:
        now = time.time()
        with self.lock:
            self.conn.execute("DELETE FROM expiring_notes WHERE expires_at <= ?", (now,))
            self.conn.commit()
            rows = self.conn.execute("SELECT id, content, expires_at FROM expiring_notes ORDER BY expires_at ASC").fetchall()
        if not rows:
            return "Aktif süreli not yok."
        return "Süreli Notlar: " + " | ".join(
            f"#{r[0]} {r[1]} ({int((r[2]-now)//86400)}g)" if (r[2]-now) >= 86400 else f"#{r[0]} {r[1]} ({max(1, int((r[2]-now)//3600))}sa)"
            for r in rows
        )

    def manage_quotes(self, action: str = "random", quote: str = "", source: str = "") -> str:
        with self.lock:
            if action == "add" and quote.strip():
                self.conn.execute("INSERT INTO quote_vault (quote, source, created_at) VALUES (?, ?, ?)", (quote.strip(), source.strip() or "Kişisel", time.time()))
                self.conn.commit()
                return "Alıntı kaydedildi."
            rows = self.conn.execute("SELECT quote, source FROM quote_vault").fetchall()
        if not rows:
            return '"Basitlik, karmaşıklığın en üst düzeyidir." - Frederic Chopin'
        q, s = random.choice(rows)
        return f'"{q}" - {s}'

    def link_kg(self, src: str, rel: str, dst: str) -> str:
        with self.lock:
            self.conn.execute(
                "INSERT INTO kg_edges (src, rel, dst, weight, updated_at) VALUES (?, ?, ?, 1.0, ?) "
                "ON CONFLICT(src, rel, dst) DO UPDATE SET weight=kg_edges.weight+1.0, updated_at=excluded.updated_at",
                (src.strip(), rel.strip(), dst.strip(), time.time())
            )
            self.conn.commit()
        return f"İlişki eklendi: {src.strip()} -[{rel.strip()}]-> {dst.strip()}"

    def query_kg(self, query: str = "") -> str:
        q = tr_lower(query.strip())
        with self.lock:
            rows = self.conn.execute("SELECT src, rel, dst FROM kg_edges ORDER BY weight DESC, updated_at DESC LIMIT 30").fetchall()
        hits = [f"{r[0]} -[{r[1]}]-> {r[2]}" for r in rows if not q or q in tr_lower(f"{r[0]} {r[1]} {r[2]}")]
        return "Bilgi Grafı: " + (" | ".join(hits[:15]) if hits else "Bağlantı yok.")

    def log_dream(self, text: str, motifs: str = "") -> str:
        m_list = [m.strip() for m in (motifs or "").split(",") if m.strip()]
        with self.lock:
            self.conn.execute("INSERT INTO dream_logs (text, motifs, created_at) VALUES (?, ?, ?)", (text.strip(), ", ".join(m_list), time.time()))
            self.conn.commit()
        for i, m_val in enumerate(m_list):
            self.link_kg("Rüya", "motif", m_val)
            if i + 1 < len(m_list):
                self.link_kg(m_list[i], "rüya_bağı", m_list[i + 1])
        return f"Rüya kaydedildi ({len(m_list)} motif bilgi grafına işlendi)."

    def list_dreams(self) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT text, motifs, created_at FROM dream_logs ORDER BY id DESC LIMIT 10").fetchall()
        return "\n".join(f"- [{datetime.fromtimestamp(r[2], TR_TZ).strftime('%d.%m %H:%M')}] {r[0][:90]} | Motif: {r[1] or '-'}" for r in rows) if rows else "Kayıtlı rüya yok."

    def add_milestone(self, project: str, step: str) -> str:
        with self.lock:
            self.conn.execute("INSERT INTO project_milestones (project_name, step_title, done, created_at) VALUES (?, ?, 0, ?)",
                              (project.strip(), step.strip(), time.time()))
            self.conn.commit()
        return f"[{project.strip()}] hedefine adım eklendi: {step.strip()}"

    def complete_milestone(self, mid: int) -> str:
        with self.lock:
            cur = self.conn.execute("UPDATE project_milestones SET done = 1 WHERE id = ?", (int(mid),))
            self.conn.commit()
            return f"Kilometre taşı #{mid} tamamlandı." if cur.rowcount else f"#{mid} bulunamadı."

    def list_milestones(self) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT id, project_name, step_title, done FROM project_milestones ORDER BY id ASC").fetchall()
        if not rows:
            return "Kayıtlı proje hedefi yok. Kullanım: /proje_hedef <Proje> | <Adım>"
        done_n = sum(1 for r in rows if r[3])
        return f"Proje Hedefleri (%{int(round(done_n / len(rows) * 100))}): " + " | ".join(
            f"[{'✓' if r[3] else ' '}] #{r[0]} ({r[1]}) {r[2]}" for r in rows
        )

    def glossary_op(self, term: str = "", definition: str = "") -> str:
        if term.strip() and definition.strip():
            with self.lock:
                self.conn.execute("INSERT OR REPLACE INTO personal_glossary (term, definition, updated_at) VALUES (?, ?, ?)",
                                  (tr_lower(term.strip()), definition.strip(), time.time()))
                self.conn.commit()
            return f"Terim kaydedildi: {term.strip()}"
        q = tr_lower(term.strip())
        with self.lock:
            rows = self.conn.execute("SELECT term, definition FROM personal_glossary ORDER BY term ASC").fetchall()
        hits = [f"{r[0]}: {r[1]}" for r in rows if not q or q in r[0] or q in tr_lower(r[1])]
        return "Terimler: " + (" | ".join(hits) if hits else "Kayıt yok.")

    def log_episode(self, etype: str, summary: str, tag: str = "genel") -> str:
        with self.lock:
            self.conn.execute("INSERT INTO episodic_events (event_type, summary, context_tag, timestamp) VALUES (?, ?, ?, ?)",
                              (etype.strip() or "olay", summary.strip(), tag.strip() or "genel", time.time()))
            self.conn.commit()
        return f"Olay kaydedildi [{etype.strip()}]: {summary.strip()}"

    def list_episodes(self, limit: int = 12) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT event_type, summary, context_tag, timestamp FROM episodic_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return "\n".join(f"- [{datetime.fromtimestamp(r[3], TR_TZ).strftime('%d.%m %H:%M')}] ({r[0]}/{r[2]}) {r[1]}" for r in reversed(rows)) if rows else "Kayıtlı episodik olay yok."

    def wait48_op(self, action: str = "list", item: str = "") -> str:
        if action == "add" and item.strip():
            with self.lock:
                self.conn.execute("INSERT INTO wait48_queue (item, due_ts) VALUES (?, ?)", (item.strip(), time.time() + 48 * 3600))
                self.conn.commit()
            return f"48 saat bekleme listesine eklendi: '{item.strip()}'."
        with self.lock:
            rows = self.conn.execute("SELECT id, item, due_ts FROM wait48_queue ORDER BY id DESC LIMIT 10").fetchall()
        if not rows:
            return "48 saat bekleme listesi boş."
        now_t = time.time()
        return "48s Bekleme: " + " | ".join(
            f"#{rid} {it} ({'SÜRESİ DOLDU' if max(0, int((dts - now_t) // 3600)) == 0 else f'{max(0, int((dts - now_t) // 3600))}sa kaldı'})"
            for rid, it, dts in rows
        )

    def checklist_op(self, action: str = "list", payload: str = "") -> str:
        act = tr_lower(action.strip())
        with self.lock:
            if act in ("ekle", "add") and payload.strip():
                cur = self.conn.execute("INSERT INTO daily_checklist (text, done) VALUES (?, 0)", (payload.strip(),))
                self.conn.commit()
                return f"Kontrol maddesi #{cur.lastrowid} eklendi: {payload.strip()}"
            if act in ("tamam", "done", "kapat") and payload.strip().lstrip("#").isdigit():
                cid = int(payload.strip().lstrip("#"))
                cur = self.conn.execute("UPDATE daily_checklist SET done = 1 WHERE id = ?", (cid,))
                self.conn.commit()
                return f"Madde #{cid} tamamlandı." if cur.rowcount else "Madde bulunamadı."
            if act in ("temizle", "clear"):
                cur = self.conn.execute("DELETE FROM daily_checklist WHERE done = 1")
                self.conn.commit()
                return f"{cur.rowcount} tamamlanmış madde temizlendi."
            rows = self.conn.execute("SELECT id, text, done FROM daily_checklist ORDER BY id ASC").fetchall()
        return "Günlük Kontrol: " + " | ".join(f"[{'✓' if r[2] else ' '}] #{r[0]} {r[1]}" for r in rows) if rows else "Günlük kontrol listesi boş. Kullanım: /kontrol ekle <madde>"

    def subscription_op(self, name: str = "", monthly_tl: Optional[float] = None, renew_day: int = 1) -> str:
        with self.lock:
            if name.strip() and monthly_tl is not None:
                rday = max(1, min(31, int(renew_day)))
                self.conn.execute("INSERT INTO subscriptions (name, monthly_tl, renew_day) VALUES (?, ?, ?)", (name.strip(), float(monthly_tl), rday))
                self.conn.commit()
                tot = self.conn.execute("SELECT COALESCE(SUM(monthly_tl), 0) FROM subscriptions").fetchone()[0]
                return f"Abonelik '{name.strip()}' ({float(monthly_tl):.2f} TL/ay, gün {rday}) eklendi. Toplam: {float(tot):.2f} TL/ay."
            rows = self.conn.execute("SELECT name, monthly_tl, renew_day FROM subscriptions ORDER BY id ASC").fetchall()
        if not rows:
            return "Kayıtlı abonelik yok. Kullanım: /abonelik <ad> <tutar> [gün]"
        tot = sum(float(r[1]) for r in rows)
        return f"Toplam {tot:.2f} TL/ay ({tot * 12:.0f} TL/yıl) | " + ", ".join(f"{r[0]} ({float(r[1]):.0f} TL, g.{r[2]})" for r in rows)

    def subtask_op(self, parent_task_id: int, action: str = "liste", payload: str = "") -> str:
        act = tr_lower((action or "liste").strip())
        with self.lock:
            if act in ("ekle", "add") and payload.strip():
                cur = self.conn.execute("INSERT INTO subtasks (parent_task_id, title, done) VALUES (?, ?, 0)", (int(parent_task_id), payload.strip()))
                self.conn.commit()
                return f"Alt görev #{cur.lastrowid} eklendi (Görev #{parent_task_id}): {payload.strip()}"
            if act in ("tamamla", "tamam", "done", "kapat") and payload.strip().lstrip("#").isdigit():
                sid = int(payload.strip().lstrip("#"))
                cur = self.conn.execute("UPDATE subtasks SET done = 1 WHERE id = ?", (sid,))
                self.conn.commit()
                return f"Alt görev #{sid} tamamlandı." if cur.rowcount else f"Alt görev #{sid} bulunamadı."
            rows = self.conn.execute("SELECT id, title, done FROM subtasks WHERE parent_task_id = ? ORDER BY id ASC", (int(parent_task_id),)).fetchall()
        if not rows:
            return f"Görev #{parent_task_id} için alt görev yok."
        done_c = sum(1 for r in rows if r[2])
        return f"Görev #{parent_task_id} alt görevleri (%{int(round(done_c / len(rows) * 100))}): " + " | ".join(
            f"[{'✓' if r[2] else ' '}] #{r[0]} {r[1]}" for r in rows
        )

    def reading_list_op(self, action: str = "liste", item: str = "", note: str = "") -> str:
        act = tr_lower((action or "liste").strip())
        with self.lock:
            if act in ("ekle", "add") and item.strip():
                self.conn.execute("INSERT INTO reading_list (item, note) VALUES (?, ?)", (item.strip(), note.strip()))
                self.conn.commit()
                return f"Okuma/izleme listesine eklendi: {item.strip()}"
            rows = self.conn.execute("SELECT id, item, note FROM reading_list ORDER BY id ASC").fetchall()
        if not rows:
            return "Okuma/izleme listesi boş. Kullanım: /izle_liste ekle <başlık> [not]"
        if act in ("rastgele", "sec", "seç", "random", "pop"):
            pick = random.choice(rows)
            return f"Öneri: {pick[1]}" + (f" ({pick[2]})" if pick[2] else "")
        return "Liste: " + " | ".join(f"#{r[0]} {r[1]}" + (f" ({r[2]})" if r[2] else "") for r in rows)

    def kv_set(self, ns: str, k: str, v: str):
        with self.lock:
            self.conn.execute("INSERT INTO kv_store (ns, k, v) VALUES (?, ?, ?) ON CONFLICT(ns, k) DO UPDATE SET v=excluded.v",
                              (ns, tr_lower(k.strip()), v))
            self.conn.commit()

    def kv_get(self, ns: str, k: str) -> Optional[str]:
        with self.lock:
            row = self.conn.execute("SELECT v FROM kv_store WHERE ns = ? AND k = ?", (ns, tr_lower(k.strip()))).fetchone()
            return row[0] if row else None

    def kv_all(self, ns: str) -> Dict[str, str]:
        with self.lock:
            rows = self.conn.execute("SELECT k, v FROM kv_store WHERE ns = ? ORDER BY k ASC", (ns,)).fetchall()
            return {r[0]: r[1] for r in rows}

    def session_stats(self) -> str:
        with self.lock:
            s_cnt = self.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            m_cnt = self.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            u_cnt = self.conn.execute("SELECT COUNT(*) FROM messages WHERE role = 'user'").fetchone()[0]
            a_cnt = self.conn.execute("SELECT COUNT(*) FROM messages WHERE role = 'model'").fetchone()[0]
        return f"Sohbet İstatistiği -> Toplam Sohbet: {s_cnt} | Mesaj: {m_cnt} (Sen: {u_cnt}, Jarvis: {a_cnt}) | Ort/Sohbet: {(m_cnt / s_cnt) if s_cnt else 0.0:.1f}"

    def check_contradiction(self, new_fact: str) -> str:
        nf = tr_lower((new_fact or "").strip())
        if not nf:
            return "Kontrol edilecek bilgi boş. Kullanım: /celiski <bilgi>"
        toks_new = {w for w in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+", nf) if len(w) >= 4}
        matches = [
            fact for fact in self.get_facts()
            if tr_lower(fact) != nf and len(toks_new & {w for w in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+", tr_lower(fact)) if len(w) >= 4}) >= 2
        ]
        return "Benzer/çelişebilecek kayıtlar: " + " | ".join(matches[:3]) if matches else "Kayıtlı hafıza maddeleriyle çakışma bulunmadı."

    def vocab_stats(self) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT text FROM messages WHERE role = 'user' ORDER BY id DESC LIMIT 150").fetchall()
        if not rows:
            return "Kelime analizi için mesaj geçmişi yok."
        stop = {"ve", "bir", "bu", "da", "de", "mi", "mı", "ne", "için", "ile", "ama", "çok", "ben", "sen", "var", "yok", "gibi", "daha", "olan"}
        freq: Dict[str, int] = {}
        tot = 0
        for (txt_m,) in rows:
            for w in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]{3,}", tr_lower(txt_m)):
                if w not in stop:
                    freq[w] = freq.get(w, 0) + 1
                    tot += 1
        top = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:8]
        return f"Son {len(rows)} mesaj -> Toplam {tot} anahtar kelime ({len(freq)} benzersiz) | Sık: " + ", ".join(f"{k}({v})" for k, v in top)

    def rhythm_stats(self) -> str:
        with self.lock:
            m_ts = [r[0] for r in self.conn.execute("SELECT timestamp FROM messages WHERE role = 'user'").fetchall()]
            s_rows = self.conn.execute("SELECT timestamp, minutes FROM study_logs").fetchall()
        if not m_ts and not s_rows:
            return "Ritim analizi için yeterli zaman verisi yok."
        buckets = {h: 0.0 for h in range(24)}
        for ts in m_ts:
            buckets[datetime.fromtimestamp(ts, TR_TZ).hour] += 1.0
        for ts, mins in s_rows:
            buckets[datetime.fromtimestamp(ts, TR_TZ).hour] += float(mins) / 10.0
        peaks = sorted(buckets.items(), key=lambda x: x[1], reverse=True)[:3]
        return f"En aktif saat dilimlerin: {', '.join(f'{h:02d}:00-{h:02d}:59' for h, sc in peaks if sc > 0) or 'belirlenemedi'}."

    def pin_message(self, text: str, role: str = "model") -> str:
        clean = (text or "").strip()
        if not clean:
            return "Sabitlenecek mesaj boş."
        with self.lock:
            self.conn.execute("INSERT INTO pinned_messages (role, text, created_at) VALUES (?, ?, ?)", (role, clean, time.time()))
            self.conn.commit()
        return f"Mesaj sabitlendi: {clean[:80]}"

    def list_pinned_messages(self, limit: int = 15) -> str:
        with self.lock:
            rows = self.conn.execute("SELECT id, text, created_at FROM pinned_messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return "\n".join(f"#{r[0]} [{datetime.fromtimestamp(r[2], TR_TZ).strftime('%d.%m %H:%M')}] {r[1][:140]}" for r in rows) if rows else "Sabitlenmiş mesaj yok."

    def postpone_task(self, kw_or_id: str, new_due: str) -> str:
        raw = (kw_or_id or "").strip().lstrip("#")
        d_str = (new_due or "").strip()
        if tr_lower(d_str) in ("yarin", "yarın"):
            d_str = (datetime.now(TR_TZ) + timedelta(days=1)).strftime("%Y-%m-%d")
        with self.lock:
            for tid, title in self.conn.execute("SELECT id, title FROM tasks WHERE done = 0").fetchall():
                if (raw.isdigit() and tid == int(raw)) or (raw and tr_lower(raw) in tr_lower(title)):
                    self.conn.execute("UPDATE tasks SET due_date = ? WHERE id = ?", (d_str, tid))
                    self.conn.commit()
                    return f"'{title}' görevi {d_str} tarihine ertelendi."
        return "Eşleşen açık görev bulunamadı."

    def edit_fact(self, old_kw: str, new_fact: str) -> str:
        kw, nf = tr_lower((old_kw or "").strip()), (new_fact or "").strip()
        if not kw or not nf:
            return "Kullanım: /bilgi_duzenle <eski_kelime> | <yeni_bilgi>"
        with self.lock:
            for fid, fact in self.conn.execute("SELECT id, fact FROM facts").fetchall():
                if kw in tr_lower(fact):
                    self.conn.execute("UPDATE facts SET fact = ?, updated_at = ? WHERE id = ?", (nf, time.time(), fid))
                    self.conn.commit()
                    return f"Hafıza güncellendi: '{fact}' -> '{nf}'"
        return "Eşleşen hafıza kaydı bulunamadı."

    def merge_sessions(self, src_id: int, dst_id: int) -> str:
        s_id, d_id = int(src_id), int(dst_id)
        if s_id == d_id:
            return "Aynı sohbet birleştirilemez."
        with self.lock:
            if not self.conn.execute("SELECT id FROM sessions WHERE id = ?", (s_id,)).fetchone() or not self.conn.execute("SELECT id FROM sessions WHERE id = ?", (d_id,)).fetchone():
                return "Kaynak veya hedef sohbet bulunamadı."
            self.conn.execute("UPDATE messages SET session_id = ? WHERE session_id = ?", (d_id, s_id))
            self.conn.execute("DELETE FROM sessions WHERE id = ?", (s_id,))
            self.current_session_id = d_id
            self.conn.commit()
        set_state("session_seq", int(get_state("session_seq") or 0) + 1)
        return f"#{s_id} sohbeti #{d_id} sohbetiyle birleştirildi."

    def last_status_snapshot(self) -> str:
        with self.lock:
            s_row = self.conn.execute("SELECT id, title FROM sessions WHERE id = ?", (self.current_session_id,)).fetchone()
            t_row = self.conn.execute("SELECT id, title FROM tasks WHERE done = 0 ORDER BY id DESC LIMIT 1").fetchone()
            w_row = self.conn.execute("SELECT title, spot FROM watch_progress ORDER BY updated_at DESC LIMIT 1").fetchone()
        return f"Son Durum -> Sohbet: {f'#{s_row[0]} {s_row[1]}' if s_row else '-'} | Son Görev: {f'#{t_row[0]} {t_row[1]}' if t_row else 'Yok'} | Son İzleme: {f'{w_row[0]} ({w_row[1]})' if w_row else 'Yok'}"

    def write_daily_digest(self) -> str:
        day_s = datetime.now(TR_TZ).strftime("%Y-%m-%d")
        fp = os.path.join(LOGS_DIR, f"{day_s}.md")
        ts_all = self.get_tasks(include_done_today=True)
        done_l = [t["title"] for t in ts_all if t["done"]]
        open_l = [t["title"] for t in ts_all if not t["done"]]
        lines = [
            f"# Günlük Özet — {day_s}\n",
            f"- **Tamamlanan Görevler ({len(done_l)}):** " + (", ".join(done_l) if done_l else "Yok"),
            f"- **Açık Görevler ({len(open_l)}):** " + (", ".join(open_l) if open_l else "Yok"),
            f"- **Çalışma:** {self.get_study_summary(1)}",
            f"- **Harcama:** {self.budget_summary(1)}",
        ]
        with open(fp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return f"Günlük özet kaydedildi: {fp}"

    def vacuum_if_needed(self):
        try:
            if os.path.exists(self.db_path) and os.path.getsize(self.db_path) > 10 * 1024 * 1024:
                with self.lock:
                    self.conn.execute("VACUUM;")
                log_event("SQLite VACUUM tamamlandı.")
        except Exception:
            pass

    def close(self):
        with self.lock:
            try:
                self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            except Exception:
                pass
            try:
                self.conn.close()
            except Exception:
                pass


def _latest_db_mtime(db_path: str) -> float:
    m = os.path.getmtime(db_path) if os.path.exists(db_path) else 0.0
    wal_p = db_path + "-wal"
    if os.path.exists(wal_p):
        m = max(m, os.path.getmtime(wal_p))
    return m


def backup_database_if_changed():
    """v35.10: WAL değişimlerini algılar, geçici dosyaya yedekler, doğrular ve atomik değiştirir."""
    if not os.path.exists(DB_FILE):
        return
    today = datetime.now(TR_TZ).strftime("%Y-%m-%d")
    dest = os.path.join(BACKUP_DIR, f"memory_{today}.db")
    src_mtime = _latest_db_mtime(DB_FILE)
    if not os.path.exists(dest) or src_mtime > os.path.getmtime(dest):
        tmp_dest = dest + ".tmp"
        src_conn, dst_conn = None, None
        backup_ok = False
        try:
            if os.path.exists(tmp_dest):
                os.remove(tmp_dest)
            src_conn = sqlite3.connect(DB_FILE, timeout=5.0)
            dst_conn = sqlite3.connect(tmp_dest)
            src_conn.backup(dst_conn, pages=64)
            dst_conn.commit()
            chk = dst_conn.execute("PRAGMA integrity_check").fetchone()
            if chk and str(chk[0]).lower() == "ok":
                backup_ok = True
            else:
                log_event(f"Uyarı: DB yedek bütünlük kontrolü başarısız ({chk}); eski yedek korundu.")
        except Exception as e:
            log_event(f"DB yedek hatası: {e}")
        finally:
            if dst_conn:
                dst_conn.close()
            if src_conn:
                src_conn.close()

        if backup_ok:
            os.replace(tmp_dest, dest)
            for f_old in sorted(glob.glob(os.path.join(BACKUP_DIR, "memory_*.db")))[:-7]:
                try:
                    os.remove(f_old)
                except OSError:
                    pass
        else:
            if os.path.exists(tmp_dest):
                try:
                    os.remove(tmp_dest)
                except OSError:
                    pass
