# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Aşama 3 Birim Testleri (settings, security ve rag.py float32 BLOB)."""

import json
import sqlite3
import threading
import unittest
from unittest.mock import patch

import settings
import security
import rag


class _DummyMemory:
    def __init__(self, with_legacy_json: bool = False):
        self.lock = threading.RLock()
        self.has_fts5 = False
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.execute(
            """
            CREATE TABLE rag_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT,
                page_no INTEGER,
                content TEXT,
                mtime REAL
            )
            """
        )
        if with_legacy_json:
            self.conn.execute(
                """
                CREATE TABLE rag_vectors (
                    chunk_id INTEGER PRIMARY KEY,
                    model TEXT NOT NULL,
                    vec_json TEXT NOT NULL
                )
                """
            )
            self.conn.execute(
                "INSERT INTO rag_chunks (filename, page_no, content, mtime) VALUES (?, ?, ?, ?)",
                ("fizik.txt", 1, "Newton hareket yasaları ve ivme hesabı", 1.0),
            )
            self.conn.execute(
                "INSERT INTO rag_vectors (chunk_id, model, vec_json) VALUES (?, ?, ?)",
                (1, rag.OLLAMA_EMBED_MODEL, json.dumps([1.0, 0.0, 0.0, 0.0])),
            )
            self.conn.commit()

    def close(self):
        self.conn.close()


class TestAsama3SettingsAndSecurity(unittest.TestCase):
    def test_settings_version_and_ollama_ram_guard(self):
        self.assertEqual(settings.APP_VERSION, "v35.10")
        self.assertEqual(settings.OLLAMA_KEEP_ALIVE, "0")

    def test_security_weak_pin(self):
        self.assertTrue(security.is_weak_pin("1234"))
        self.assertTrue(security.is_weak_pin("111111"))
        self.assertFalse(security.is_weak_pin("849271"))

    def test_security_mask_sensitive_text(self):
        sample = "token=abc123 ve IBAN TR120006200000000012345678"
        masked = security.mask_sensitive_text(sample)
        self.assertNotIn("TR120006200000000012345678", masked)
        self.assertIn("[IBAN_GIZLENDI]", masked)

    def test_security_ssrf_blocks_loopback(self):
        ok, _ = security.is_safe_public_url("http://127.0.0.1:8080/admin")
        self.assertFalse(ok)
        ok_meta, _ = security.is_safe_public_url("http://metadata.google.internal/")
        self.assertFalse(ok_meta)

    def test_security_password_encryption_roundtrip(self):
        payload = b"Robot Core v35.10 gizli yedek"
        enc = security.encrypt_bytes_with_password(payload, "GucluParola!2026")
        dec = security.decrypt_bytes_with_password(enc, "GucluParola!2026")
        self.assertEqual(dec, payload)
        with self.assertRaises(ValueError):
            security.decrypt_bytes_with_password(enc, "YanlisParola")


class TestAsama3RagBlob(unittest.TestCase):
    def test_pack_unpack_float32_blob(self):
        vec = [0.25, -0.5, 1.0, 0.125]
        blob = rag._pack_vector(vec)
        self.assertIsInstance(blob, bytes)
        self.assertEqual(len(blob), len(vec) * 4)
        unpacked = rag._unpack_vector(blob)
        for a, b in zip(vec, unpacked):
            self.assertAlmostEqual(a, b, places=6)

    def test_cosine_similarity(self):
        self.assertAlmostEqual(rag._cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0, places=6)
        self.assertAlmostEqual(rag._cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0, places=6)
        self.assertAlmostEqual(rag._cosine_similarity([1.0, 0.0], [-1.0, 0.0]), -1.0, places=6)

    def test_legacy_vec_json_migrates_to_vec_blob(self):
        mem = _DummyMemory(with_legacy_json=True)
        try:
            with mem.lock:
                rag._ensure_vec_table(mem.conn)
                row = mem.conn.execute(
                    "SELECT vec_blob FROM rag_vectors WHERE chunk_id = 1"
                ).fetchone()
            self.assertIsNotNone(row)
            self.assertIsInstance(row[0], (bytes, bytearray))
            vec = rag._unpack_vector(row[0])
            self.assertEqual(len(vec), 4)
            self.assertAlmostEqual(vec[0], 1.0, places=6)
        finally:
            mem.close()

    def test_search_notes_rag_skips_disk_scan_by_default(self):
        mem = _DummyMemory(with_legacy_json=True)
        try:
            with patch.object(rag, "index_notes_folder") as mock_index, \
                 patch.object(rag, "_get_embedding", return_value=[1.0, 0.0, 0.0, 0.0]):
                hits = rag.search_notes_rag(mem, "Newton", top_k=3)
            mock_index.assert_not_called()
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["file"], "fizik.txt")
        finally:
            mem.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
