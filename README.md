<img width="1917" height="1022" alt="Ekran görüntüsü 2026-12-27 233121" src="https://github.com/user-attachments/assets/ef3bb403-7790-4886-a9f7-bb19ebdda6fb" />
<img width="1917" height="1022" alt="Ekran görüntüsü 2026-12-27 233121" src="https://github.com/user-attachments/assets/0a9d5107-81fe-4a6b-9997-ae5258a541dd" />
# Jarvis / Robot Core (v35.10)

A modular Python AI assistant for desktop, mobile control panel (PWA), and a future ESP32 robot body — featuring multi-tier LLM routing (Gemini + local Ollama fallback), natural streaming TTS with barge-in, RAG study memory, MCP support, and live sports/F1 alerts.

> **Quick Download (Windows):** You can download the ready-to-run portable `.exe` from the [Releases (v35.10)](https://github.com/halilemrevural173/jarvis-ai-assistant/releases/latest) page.

## Key Features
- **Multi-Tier AI Router (`ai_router.py` + `local_router.py`):** Gemini API key rotation, model backoff, 0 ms local commands, and automatic offline fallback to local `gemma3:4b` (Ollama) during outages or quota limits.
- **Natural Voice & Barge-in (`audio.py` + `gemini_tts.py` + `streaming_tts.py` + `barge_in.py`):** Sentence-level Gemini TTS (`x-goog-api-key` header), `edge-tts`, and offline Windows SAPI fallback with race-free generation-counter barge-in.
- **Security & Settings Architecture (`settings.py` + `security.py`):** Single-source settings/state management, local `.env` loader, PBKDF2-SHA256 PIN verification, brute-force lockout, SHA-256 session tokens, SSRF protection, and secret masking.
- **Live Sports & F1 Tracking (`sports_live.py` + `proactive_rules.py`):** Real-time Galatasaray match alerts (goals, red cards, halftime/second half, extra time, penalties, full time) and a 6-hour cached F1 calendar.
- **Mobile & Desktop Control Panel (`web_server.py` + `web/`):** SSE live notifications, QR code pairing, PWA support (`http://<local-ip>:8766`), and `pywebview` desktop UI.
- **Memory, Study-Note RAG & MCP (`memory.py` + `rag.py` + `plugins_mgr.py` + `mcp_notes_server.py`):** SQLite WAL + FTS5 + `float32` BLOB vector search, SM-2 spaced repetition flashcards, plugin loader, and MCP stdio server bridge.
- **Self-Healing & ESP32 (`self_heal.py` + `esp32_protocol.py` + `body_bridge.py`):** Circuit breaker (`/api/self_heal`), WebSocket body bridge, and standardized JSON state packet (`/api/esp32`).

## Quick Start (From Source)

### 1. Set Up the Environment
```powershell
git clone [https://github.com/halilemrevural173/jarvis-ai-assistant.git](https://github.com/halilemrevural173/jarvis-ai-assistant.git)
cd jarvis-ai-assistant
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your keys (`.env` is ignored by `.gitignore`):
```powershell
Copy-Item .env.example .env
```
Required/optional variables:
- `GEMINI_API_KEY` or `JARVIS_API_KEYS`
- `API_SPORTS_KEY` (for live Galatasaray & F1 data)
- `JARVIS_WEB_PIN` (a random 6-digit PIN is generated on first launch if left empty)
- `JARVIS_WS_TOKEN` / `JARVIS_WEBHOOK_TOKEN`

### 3. Run
```powershell
python main.py
# or
.\JarvisBaslat.bat
```

### 4. Build Portable `.exe` (Optional)
```powershell
pip install pyinstaller
python build_exe.py
```
Keep `.env`, `robot_memory.db`, and other local data files in the same folder when running `Jarvis.exe`.

## Tests
```powershell
python -m unittest -v test_asama2.py test_asama3_rag.py test_asama4.py
python test_suite.py
python self_diag.py
```

## Security Note
- Never commit real API keys, `secrets.dpapi`, `auth_state.json`, `robot_settings.json`, `robot_memory.db`, `mcp_servers.json`, or `.env` to GitHub.

---

### Türkçe Özet
Kişisel bilgisayar, mobil kontrol paneli (PWA) ve gelecekteki ESP32 robot gövdesi için modüler Python yapay zeka asistanı. Hazır Windows sürümünü [Releases (v35.10)](https://github.com/halilemrevural173/jarvis-ai-assistant/releases/latest) sayfasından indirip `.env.example` dosyasının adını `.env` yaparak kendi API anahtarlarınızla çalıştırabilirsiniz.

## License
Released under the [MIT License](LICENSE).
