# -*- coding: utf-8 -*-
"""Gemini doğal TTS (gemini-2.5-flash-preview-tts) + edge-tts fallback için WAV üretici."""

import base64
import json
import os
import re
import tempfile
import urllib.request
import wave
from typing import Optional

import settings

_RATE_RE = re.compile(r"rate=(\d+)", re.IGNORECASE)


def _save_pcm_to_wav(pcm_bytes: bytes, out_path: str, sample_rate: int = 24000) -> str:
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit PCM
        wf.setframerate(max(8000, min(48000, int(sample_rate))))
        wf.writeframes(pcm_bytes)
    return out_path


def _parse_sample_rate(mime_type: str, default: int = 24000) -> int:
    m = _RATE_RE.search(str(mime_type or ""))
    if m:
        try:
            return max(8000, min(48000, int(m.group(1))))
        except ValueError:
            pass
    return default


def _truncate_at_word(text: str, max_chars: int = 1200) -> str:
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.strip()


def synthesize_gemini_wav(text: str, voice_name: Optional[str] = None, timeout: int = 18) -> Optional[str]:
    """Metni Gemini TTS ile insansı sese çevirir ve geçici WAV dosya yolunu döndürür."""
    api_key = (
        getattr(settings, "GEMINI_API_KEY", "")
        or os.environ.get("GEMINI_API_KEY", "")
        or os.environ.get("GOOGLE_API_KEY", "")
    ).strip()
    if not api_key:
        return None

    clean = _truncate_at_word((text or "").strip(), 1200)
    if not clean:
        return None

    model = getattr(settings, "GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
    voice = voice_name or getattr(settings, "GEMINI_TTS_VOICE", "Aoede")  # Aoede, Charon, Fenrir, Kore, Puck
    out_dir = getattr(settings, "AUDIO_DIR", None)
    if out_dir and not os.path.isdir(out_dir):
        try:
            os.makedirs(out_dir, exist_ok=True)
        except OSError:
            out_dir = None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = json.dumps({
        "contents": [{"parts": [{"text": f"Doğal, akıcı ve samimi bir Türkçe tonlamayla oku: {clean}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice}
                }
            },
        },
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parts = data["candidates"][0]["content"]["parts"]
        for p in parts:
            inline = p.get("inlineData") or {}
            b64 = inline.get("data")
            if b64:
                raw_pcm = base64.b64decode(b64)
                sample_rate = _parse_sample_rate(inline.get("mimeType", ""), default=24000)
                fd, wav_path = tempfile.mkstemp(prefix="jarvis_gtts_", suffix=".wav", dir=out_dir)
                os.close(fd)
                return _save_pcm_to_wav(raw_pcm, wav_path, sample_rate=sample_rate)
    except Exception as exc:
        try:
            settings.log_event(f"[GEMINI-TTS] Fallback'e düşülüyor: {exc}")
        except Exception:
            pass
    return None
