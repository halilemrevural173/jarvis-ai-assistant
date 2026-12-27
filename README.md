# Jarvis / Robot Core (v35.7)

Kişisel bilgisayar, mobil kontrol paneli ve gelecekteki ESP32 robot gövdesi için modüler Python yapay zeka asistanı.

## Öne Çıkan Özellikler
- **Çok Kademeli AI Yönlendirici (`ai_router.py` + `local_router.py`):** Gemini API anahtar rotasyonu, model geri çekilme (backoff), 0 ms yerel komutlar ve internet/kota kesintisinde yerel `gemma3:4b` (Ollama) yedeği.
- **Doğal Ses & Barge-in (`audio.py` + `gemini_tts.py` + `streaming_tts.py` + `barge_in.py`):** Cümle bazlı Gemini TTS (`x-goog-api-key` başlığı), `edge-tts` ve çevrimdışı Windows SAPI fallback; nesil sayacıyla yarışsız ses kesme.
- **Güvenlik & Ayar Mimarisi (`settings.py` + `security.py`):** Tek kaynaklı ayar/durum yönetimi, yerel `.env` okuyucu, PBKDF2-SHA256 PIN doğrulama, kilitlenme (lockout), SHA-256 oturum belirteçleri, SSRF koruması ve gizli veri maskeleme.
- **Canlı Spor & F1 Takibi (`sports_live.py` + `proactive_rules.py`):** Galatasaray maçlarında gol, kırmızı kart, devre arası/ikinci devre, uzatma, penaltı ve maç sonu bildirimleri; 6 saat önbellekli F1 takvimi.
- **Mobil & Masaüstü Kontrol Paneli (`web_server.py` + `web/`):** SSE destekli canlı bildirimler, QR bağlantı, PWA desteği (`http://<yerel-ip>:8766`) ve `pywebview` masaüstü arayüzü.
- **Hafıza, Ders Notu RAG & MCP (`memory.py` + `rag.py` + `plugins_mgr.py` + `mcp_notes_server.py`):** SQLite WAL + FTS5 + `float32` BLOB vektör araması, SM-2 tekrar kartları, eklenti ve MCP stdio sunucu köprüsü.
- **Hata Bekçisi & ESP32 (`self_heal.py` + `esp32_protocol.py` + `body_bridge.py`):** Circuit breaker (`/api/self_heal`), WebSocket gövde köprüsü ve standart JSON durum paketi (`/api/esp32`).

## Hızlı Kurulum ve Çalıştırma

### 1. Ortamı Hazırla
```powershell
git clone <repo-url>
cd Jarvis-GitHub
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Gizli Anahtarları Tanımla
`.env.example` dosyasını `.env` olarak kopyalayıp kendi anahtarlarını gir (`.env` dosyası `.gitignore` ile korunur):
```powershell
Copy-Item .env.example .env
```
Gerekli/opsiyonel değişkenler:
- `GEMINI_API_KEY` veya `JARVIS_API_KEYS`
- `API_SPORTS_KEY` (canlı Galatasaray & F1 verisi için)
- `JARVIS_WEB_PIN` (boş bırakılırsa ilk açılışta rastgele 6 haneli PIN üretilir)
- `JARVIS_WS_TOKEN` / `JARVIS_WEBHOOK_TOKEN`

### 3. Çalıştır
```powershell
python main.py
# veya
.\JarvisBaslat.bat
```

### 4. Tek Tıkla `.exe` Oluşturma (Opsiyonel)
```powershell
pip install pyinstaller
python build_exe.py
```
Oluşan `Jarvis.exe` dosyasını çalıştırırken `.env`, `robot_memory.db` ve diğer yerel veri dosyalarını aynı klasörde tutun.

## Testler
```powershell
python -m unittest -v test_asama2.py test_asama3_rag.py test_asama4.py
python test_suite.py
python self_diag.py
```

## Güvenlik Notu
- Gerçek API anahtarlarını, `secrets.dpapi`, `auth_state.json`, `robot_settings.json`, `robot_memory.db`, `mcp_servers.json` ve `.env` dosyalarını hiçbir zaman GitHub'a yüklemeyin.
