# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Aşama 4 Birim Test Paketi (Dış bağımlılık / internet gerektirmez)."""

import ast
import unittest
from pathlib import Path

import news_module
import voice_context

BASE_DIR = Path(__file__).resolve().parent

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Test Haber</title>
  <item>
    <title>Yapay zeka &amp; robotik gelişmesi</title>
    <description>&lt;p&gt;Yeni model tanıtıldı.&lt;/p&gt;</description>
    <link>https://example.com/1</link>
    <pubDate>Sun, 27 Dec 2026 12:00:00 +0300</pubDate>
  </item>
  <item>
    <title>Galatasaray hazırlıkları sürüyor</title>
    <description>Takım akşam antrenman yaptı.</description>
    <link>https://example.com/2</link>
    <pubDate>Sun, 27 Dec 2026 13:00:00 +0300</pubDate>
  </item>
</channel></rss>
""".encode("utf-8")


class TestAsama4VoiceContext(unittest.TestCase):
    def test_phonetic_fixes(self):
        self.assertIn("pomodoro", voice_context.apply_phonetic_fixes("pomo dor başlat"))
        self.assertIn("GS", voice_context.apply_phonetic_fixes("ci es maçı ne zaman"))
        self.assertIn("F1", voice_context.apply_phonetic_fixes("e f bir yarışı"))

    def test_context_resolution_pomodoro(self):
        ctx = voice_context.build_voice_context_snapshot(pomo_active=True)
        out, tag = voice_context.normalize_voice_transcript("dur", ctx)
        self.assertEqual(out, "/pomo dur")
        self.assertEqual(tag, "pomodoro")

    def test_context_resolution_news(self):
        ctx = voice_context.build_voice_context_snapshot()
        out, tag = voice_context.normalize_voice_transcript("teknoloji haberlerini oku", ctx)
        self.assertEqual(out, "/haber_oku teknoloji")
        self.assertEqual(tag, "news")


class TestAsama4NewsModule(unittest.TestCase):
    def setUp(self):
        news_module.clear_news_cache()

    def test_parse_rss_items(self):
        items = news_module.parse_rss_items(SAMPLE_RSS, source_name="Test", limit=5)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "Yapay zeka & robotik gelişmesi")
        self.assertEqual(items[0]["summary"], "Yeni model tanıtıldı.")

    def test_fetch_news_uses_cache(self):
        calls = {"n": 0}

        def fake_open(_url, _timeout):
            calls["n"] += 1
            return SAMPLE_RSS

        first = news_module.fetch_news("teknoloji", limit=2, url_opener=fake_open)
        second = news_module.fetch_news("teknoloji", limit=2, url_opener=fake_open)
        self.assertEqual(len(first), 2)
        self.assertEqual(len(second), 2)
        self.assertEqual(calls["n"], 1)

    def test_format_and_speech_text(self):
        def fake_open(_url, _timeout):
            return SAMPLE_RSS

        report = news_module.format_news_report("spor", limit=2, url_opener=fake_open)
        self.assertIn("SPOR", report)
        self.assertIn("Galatasaray", report)
        speech = news_module.build_news_speech_text("spor", limit=1, url_opener=fake_open)
        self.assertIn("başlıkları", speech)


class TestAsama4HandTrackerContract(unittest.TestCase):
    def test_hand_tracker_has_progress_ring(self):
        js_path = BASE_DIR / "web" / "hand_tracker.js"
        if not js_path.exists(): js_path = BASE_DIR / "hand_tracker.js"
        js = js_path.read_text(encoding="utf-8")
        self.assertIn("jarvis-gesture-ring", js)
        self.assertIn("_handleHoldGesture", js)
        self.assertIn("onProgress", js)
        self.assertIn("news_brief", js)
        self.assertIn("stroke-dashoffset", js)

    def test_python_files_parse_cleanly(self):
        for py in ("voice_context.py", "news_module.py", "test_asama4.py"):
            src = (BASE_DIR / py).read_text(encoding="utf-8")
            ast.parse(src, filename=py)


if __name__ == "__main__":
    unittest.main(verbosity=2)
