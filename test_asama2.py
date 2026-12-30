# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Aşama 2 Güvenlik ve Birim Doğrulama Test Paketi.

Dış bağımlılık (Gemini API, PyAudio, Pygame, internet) gerektirmez.
Aşama 2 yamalarının settings.py, security.py, memory.py, web_server.py, ai_router.py,
services.py ve body_bridge.py üzerinde eksiksiz çalıştığını doğrular.

Kullanım:
  python test_asama2.py
  python -m unittest -v test_asama2.py
"""

import ast
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


class TestAsama2StaticChecks(unittest.TestCase):
    """Kaynak dosyalardaki kritik Aşama 2 sözleşmelerini kontrol eder."""

    def test_no_hardcoded_weak_pin_default(self):
        cfg_text = (BASE_DIR / "settings.py").read_text(encoding="utf-8")
        self.assertNotIn('"JARVIS_WEB_PIN", "1405"', cfg_text)
        self.assertNotIn("'JARVIS_WEB_PIN', '1405'", cfg_text)

    def test_centralized_model_constants(self):
        cfg_text = (BASE_DIR / "settings.py").read_text(encoding="utf-8")
        ai_text = (BASE_DIR / "ai_router.py").read_text(encoding="utf-8")
        svc_text = (BASE_DIR / "services.py").read_text(encoding="utf-8")
        self.assertIn("GEMINI_FAST_MODELS", cfg_text)
        self.assertIn("NEURO_MODEL", cfg_text)
        self.assertIn("GEMINI_FAST_MODELS", ai_text)
        self.assertNotIn('["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]', ai_text)
        self.assertIn("model=NEURO_MODEL", svc_text)

    def test_web_server_hardening_present(self):
        ws_text = (BASE_DIR / "web_server.py").read_text(encoding="utf-8")
        self.assertIn("Content-Security-Policy", ws_text)
        self.assertIn("Permissions-Policy", ws_text)
        self.assertIn("SameSite=Strict", ws_text)
        self.assertIn('path == "/api/logout"', ws_text)
        self.assertIn("os.path.commonpath", ws_text)
        self.assertIn("check_webhook_lockout", ws_text)
        self.assertIn("Sec-Fetch-Site", ws_text)

    def test_body_bridge_remote_guard_present(self):
        bb_text = (BASE_DIR / "body_bridge.py").read_text(encoding="utf-8")
        self.assertIn("WS_ALLOW_UNAUTH_LAN", bb_text)
        self.assertIn("127.0.0.1", bb_text)

    def test_python_files_parse_cleanly(self):
        for py_path in sorted(BASE_DIR.glob("*.py")):
            src = py_path.read_text(encoding="utf-8")
            ast.parse(src, filename=py_path.name)


class TestAsama2SecurityBehavior(unittest.TestCase):
    """settings, security ve memory güvenlik fonksiyonlarının çalışma zamanı davranış testleri."""

    @classmethod
    def setUpClass(cls):
        import settings
        import security
        cls.settings = settings
        cls.security = security

    def test_version_is_v35_9(self):
        self.assertEqual(self.settings.APP_VERSION, "v35.10")

    def test_weak_pin_detection(self):
        for weak in ("", "1405", "1234", "000000", "111111", "123456", "password"):
            self.assertTrue(self.security.is_weak_pin(weak), f"Zayıf PIN yakalanamadı: {weak!r}")
        for strong in ("839472", "592041", "741852"):
            self.assertFalse(self.security.is_weak_pin(strong), f"Güçlü PIN hatalı reddedildi: {strong!r}")

    def test_pin_hash_and_lockout(self):
        ip = "198.51.100.77"
        with self.security._pin_lockout_lock:
            self.security._pin_failed_attempts.pop(ip, None)
            self.security._pin_locked_until.pop(ip, None)
        for _ in range(4):
            ok, msg = self.security.verify_pin_with_lockout(ip, "000000")
            self.assertFalse(ok)
            self.assertTrue(msg)
        ok, lock_msg = self.security.verify_pin_with_lockout(ip, "000000")
        self.assertFalse(ok)
        self.assertIn("kilitlendi", lock_msg.lower())
        with self.security._pin_lockout_lock:
            self.security._pin_failed_attempts.pop(ip, None)
            self.security._pin_locked_until.pop(ip, None)

    def test_webhook_lockout(self):
        ip = "198.51.100.88"
        self.security.record_webhook_result(ip, True)
        for _ in range(10):
            self.security.record_webhook_result(ip, False)
        allowed, msg = self.security.check_webhook_lockout(ip)
        self.assertFalse(allowed)
        self.assertIn("deneme", msg.lower())
        self.security.record_webhook_result(ip, True)
        allowed_after, _ = self.security.check_webhook_lockout(ip)
        self.assertTrue(allowed_after)

    def test_mask_sensitive_text(self):
        samples = [
            ("AIzaSyA1234567890123456789012345", "[API_KEY_GIZLENDI]"),
            ("sk-proj-1234567890abcdefghijklmnopqrstuvwxyz", "[API_KEY_GIZLENDI]"),
            (("ghp_" + "1234567890abcdefghijklmnop"), "[TOKEN_GIZLENDI]"),
            ("Authorization: Bearer abcDEF1234567890_-xyz", "[TOKEN_GIZLENDI]"),
            ("GEMINI_API_KEY=super_secret_val_123", "[GIZLI_DEGER]"),
            ("https://ornek.local/api?token=mysecretvalue123", "[TOKEN_GIZLENDI]"),
            ("TR12 0006 2000 0000 0000 1234 56", "[IBAN_GIZLENDI]"),
            ("4532-0151-1283-0366", "[KART_NO_GIZLENDI]"),
        ]
        for raw, expected in samples:
            out = self.security.mask_sensitive_text(raw)
            self.assertIn(expected, out, f"Maskeleme başarısız: {raw!r} -> {out!r}")

    def test_format_for_natural_tts(self):
        # Tarih ve sürüm numarası "virgül"e dönmemeli; gerçek ondalık dönmeli
        res = self.settings.format_for_natural_tts(
            "Tarih 26.12.2026 sürüm v35.10 skor 3.14 şart x>=5 site https://example.com/a_b"
        )
        self.assertIn("26.12.2026", res)
        self.assertIn("v35.10", res)
        self.assertIn("3 virgül 14", res)
        self.assertIn("büyük eşit", res)
        self.assertIn("bağlantı adresi", res)
        self.assertNotIn("example.com", res)

    def test_ssrf_blocks_internal_and_unsafe_urls(self):
        blocked_urls = [
            "http://127.0.0.1/",
            "http://localhost:8766/api/state",
            "http://169.254.169.254/latest/meta-data/",
            "http://100.64.0.1/",
            "http://[::ffff:127.0.0.1]/",
            "http://user:pass@93.184.216.34/",
            "http://93.184.216.34:22/",
            "file:///etc/passwd",
            "http://printer.local/",
            "https://metadata.google.internal/",
            "http://93.184.216.34/\r\nX-Injected: 1",
        ]
        for u in blocked_urls:
            ok, _ = self.security.is_safe_public_url(u)
            self.assertFalse(ok, f"SSRF URL engellenmedi: {u}")

        ok_pub, err_pub = self.security.is_safe_public_url("https://93.184.216.34/")
        self.assertTrue(ok_pub, f"Kamuya açık IP hatalı engellendi: {err_pub}")

    def test_sqlite_web_session_sha256_persistence_and_revoke(self):
        from memory import MemoryManager

        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "test_mem.db")
            mem = MemoryManager(db_path)
            try:
                tok = self.security.issue_web_session_token(client_ip="127.0.0.1", user_agent="unittest")
                expected_hash = hashlib.sha256(tok.encode("utf-8")).hexdigest()

                # Veritabanında düz metin token değil, SHA-256 özeti saklanmalı
                rows = mem.conn.execute("SELECT token_hash FROM web_sessions").fetchall()
                stored_hashes = [r[0] for r in rows]
                self.assertIn(expected_hash, stored_hashes)
                self.assertNotIn(tok, stored_hashes)

                # Bellek sözlüğünü boşalt -> SQLite üzerinden hâlâ doğrulanabilmeli (restart simülasyonu)
                with self.security._web_session_lock:
                    self.security._web_session_hashes.clear()
                self.assertTrue(self.security.validate_web_session_token(tok))

                # İptal (logout) sonrası geçersiz olmalı
                self.assertTrue(self.security.revoke_web_session_token(tok))
                self.assertFalse(self.security.validate_web_session_token(tok))
            finally:
                self.security.bind_session_store(None)
                mem.close()

    def test_add_fact_masks_secrets(self):
        from memory import MemoryManager

        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "test_fact.db")
            mem = MemoryManager(db_path)
            try:
                mem.add_fact("Anahtarım AIzaSyA1234567890123456789012345 olarak duruyor")
                facts = mem.get_facts()
                self.assertTrue(any("[API_KEY_GIZLENDI]" in f for f in facts))
                self.assertFalse(any("AIzaSyA" in f for f in facts))
            finally:
                self.security.bind_session_store(None)
                mem.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
