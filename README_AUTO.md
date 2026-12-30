# Jarvis AI Assistant (`robot_core` v35.10)

Tamamen yerel, sıfır API zorunluluğunda çalışan modüler Python kişisel yapay zeka asistanı.

- **Kök modül sayısı:** 122
- **Yakalanan komut tetikleyicisi:** 72
- **Standart:** BOM'suz UTF-8, yerel SQLite/JSON, modüler mimari

## Hızlı Başlatma
```powershell
python self_coder.py        # Genel sözdizimi ve BOM taraması
python cockpit_hud.py       # Kokpit HUD v2 durum kontrolü
python release_builder.py   # Temiz sürüm kontrolü
```

## Kök Modüller
| Modül | Açıklama |
| :--- | :--- |
| `agent_swarm.py` | Robot Core v35.10 — Çoklu-Ajan Beyin Koordinatörü (Analist + Planlayıcı + Uygulayıcı). |
| `ai_router.py` | Robot Core v35.10 — Gemini Router (3 Kademeli Akıllı Yönlendirme + Ollama gemma3:4b) & 0-API Yerel Niyet Yönlen |
| `audio.py` | Robot Core v35.10 — Seslendirme (Aşama 3: Nesil Sayacıyla Yarışsız İptal + Thread-Safe WakeWord). |
| `auto_architect.py` | Robot Core v35.10 — Auto Architect: Salt-okuma mimari denetim & refactor planlayıcı (sıfır API). |
| `autonomous_planner.py` | Robot Core v35.10 — Otonom Çok Adımlı Hedef Planlayıcı Ajan (sıfır API). |
| `backup_verifier.py` | Robot Core v35.10 — Backup Verifier: dist/ altındaki son .zip yedeğini doğrular (sıfır API). |
| `barge_in.py` | Asistan konuşurken anında susturma (Barge-in) koordinatörü. |
| `body_bridge.py` | Robot Core v35.10 — ESP32 WebSocket Köprüsü (Aşama 3: Makro İptal Event'i + Telemetri Doğrulama + Thread-Safe). |
| `build_exe.py` | Tek tıkla çalıştırılabilir Jarvis.exe oluşturucu (PyInstaller). |
| `chaos_test.py` | Robot Core v35.10 — Chaos Test: Çoklu thread Event Bus, MemOS & Flight Recorder stres testi. |
| `clean_exit.py` | Robot Core v35.10 — Clean Exit: Kapanışta hyper_loop ve PID kilidini temiz kapatan kanca. |
| `clipboard_history.py` | Robot Core v35.10 — Clipboard History: Son 30 pano kaydı ve hızlı arama (sıfır API). |
| `clipboard_tools.py` | Robot Core v35.10 — Sıfır bağımlılık yerel Windows pano (clipboard) araçları. |
| `cluster_sync.py` | Robot Core v35.10 — Cluster Sync: Policy Guard korumalı kalıcı SQLite görev kuyruğu (sıfır API). |
| `cockpit_hud.py` | Robot Core v35.10 — Kokpit HUD v2: Canlı İzleme & Tek Tıkla Kontrol Paneli (http://127.0.0.1:8770). |
| `code_runner.py` | Robot Core v35.10 — Code Runner: AST Import Filtreli İzole Subprocess Python Çalıştırıcı (sıfır API). |
| `command_alias.py` | Robot Core v35.10 — Command Alias: Tek kelimelik makro zincirleri (data/aliases.json, sıfır API). |
| `commands.py` | Robot Core v35.10 — Çevrimdışı '/' Komutları, Dry-Run Onay, Sıralı Streaming TTS & Thought-Signature Korumalı A |
| `config_manager.py` | Robot Core v35.10 — Config Manager: Merkezi ayar ve şema doğrulayıcı (sıfır API). |
| `context_watcher.py` | Robot Core v35.10 — Otomatik Ekran & Uygulama Farkındalığı + Odak Modu Bekçisi. |
| `cortex_engine.py` | Robot Core v35.10 — Otonom Karar & Öncelik Motoru (Yürütücü Korteks, sıfır API). |
| `cron_scheduler.py` | Robot Core v35.10 — Sıfır API arka plan görev zamanlayıcısı ve proaktif eşik nöbetçisi. |
| `daily_digest.py` | Robot Core v35.10 — Daily Digest: Günlük özet raporu üretici (sıfır API). |
| `delta_sync.py` | Robot Core v35.10 — Delta Sync: Drive yedekleme için sadece değişen dosyaları paketler (sıfır API). |
| `desktop_ui.py` | Robot Core v35.10 — Masaüstü Kontrol Merkezi (Kapanış 'pass' Düzeltmesi + UTF-8 Pin İkonu + Thread-Safe Tray). |
| `desktop_ui_web.py` | Robot Core v35.10 — pywebview Masaüstü Arayüzü (Tkinter yerine). |
| `doc_forge.py` | Robot Core v35.10 — Doc Forge: Otomatik README.md & COMMANDS.md üretici (sıfır API). |
| `env_doctor.py` | Robot Core v35.10 — Env Doctor: Python, OS ve opsiyonel paket denetçisi (sıfır API). |
| `esp32_protocol.py` | ESP32 robot gövdesi ve uzak uydu düğüm için standart JSON durum protokolü. |
| `event_bus.py` | Robot Core v35.10 — Merkezi Sinir Sistemi: Thread-Safe Pub-Sub Olay Yolu (sıfır API). |
| `exe_preflight.py` | Robot Core v35.10 — EXE Preflight: PyInstaller öncesi yol, hiddenimport ve spec denetçisi (sıfır API). |
| `fact_checker.py` | Robot Core v35.10 — Fact Checker: Hafıza blokları arası çelişki dedektörü (sıfır API). |
| `file_watcher.py` | Robot Core v35.10 — File Watcher: Klasör değişiklik tarayıcı & Event Bus tetikleyici (sıfır API). |
| `flight_recorder.py` | Robot Core v35.10 — Kara Kutu / Flight Recorder: Canlı Trace & Performans İzleyici (sıfır API). |
| `focus_shield.py` | Robot Core v35.10 — Focus Shield: Odak/Pomodoro blok yöneticisi ve süre kaydı (sıfır API). |
| `game_launcher.py` | Robot Core v35.10 — Steam (.acf) ve Epic Games (.item) Yerel Oyun Başlatıcı. |
| `gemini_tts.py` | Gemini doğal TTS (gemini-2.5-flash-preview-tts) + edge-tts fallback için WAV üretici. |
| `google_briefing.py` | Robot Core v35.10 — Salt okunur Gmail ve Google Takvim sabah brifingi bağlayıcısı. |
| `habit_oracle.py` | Robot Core v35.10 — Alışkanlık & Öngörü Motoru (SQLite zaman/frekans modeli, sıfır API). |
| `habit_tracker.py` | Robot Core v35.10 — Habit Tracker: Günlük alışkanlık ve seri (streak) sayacı (sıfır API). |
| `hand_gesture.py` | Yerel el hareketi (Gesture) kontrol modülü. |
| `health_check.py` | Robot Core v35.10 — Health Check: Tek komutluk 0-100 sistem sağlık skoru (sıfır API). |
| `hyper_loop.py` | Robot Core v35.10 — Hyper Loop: Tüm beyin katmanlarını tek canlı döngüde birleştiren Kalp Atışı (sıfır API). |
| `live_indexer.py` | Robot Core v35.10 — Canlı Dosya İzleyici & Otomatik RAG Senkronizasyonu (sıfır API). |
| `live_mgr.py` | Robot Core v35.10 — Gemini Live Sesli Akış Motoru (Aşama 3: _session_gen Oturum Çakışma Koruması + Yankıya Daya |
| `local_rag.py` | Robot Core v35.10 — Sıfır bağımlılık SQLite FTS5 yerel bilgi tabanı (RAG). |
| `local_router.py` | İnternetsiz/kota dostu 0 ms yerel komut yönlendirici ve Ollama (gemma3:4b) fallback. |
| `log_rotator.py` | Robot Core v35.10 — Log Rotator: Büyük log/jsonl dosyalarını otomatik .bak olarak döndürür. |
| `macro_engine.py` | Robot Core v35.10 — Tek komutla çoklu aksiyon çalıştıran Makro / Rutin Motoru. |
| `main.py` | Robot Core v35.10 — Modüler Giriş Noktası (PyWebView Varsayılan + --tk Fallback). |
| `mcp_bridge.py` | Robot Core v35.10 — MCP Bridge: Evrensel JSON-RPC / MCP Araç Sunucusu (sıfır API). |
| `mcp_check.py` | Harici MCP sunucu yapılandırmasını hızlıca doğrular. |
| `mcp_notes_server.py` | Saf Python çok işlevli yerel MCP sunucusu (Ders Notları + Proje Kod Okuyucu + Sistem). |
| `media_ctrl.py` | Robot Core v35.10 — Sıfır API yerel Windows medya kontrolü (Spotify, YouTube vb.). |
| `mem_os.py` | Robot Core v35.10 — MemOS: 3 Katmanlı Hiyerarşik Hafıza (Core / Working / Archival, sıfır API). |
| `memory.py` | Robot Core v35.10 — SQLite WAL Veritabanı (WAL-Duyarlı Atomik Yedek + Güvenli Geri Yükleme + FTS5 + SM-2). |
| `memory_compact.py` | Çoklu Oturum ve Hafıza Sıkıştırma (Token şişmesini önleyen otomatik özetleyici). |
| `memory_graph.py` | Robot Core v35.10 — Zamansal & İlişkisel Kişisel Bilgi Grafiği (SQLite, sıfır API). |
| `memory_tidy.py` | Hafıza bakımı: tekrarlı kayıt tarama, eski sohbet içe aktarma ve SQLite ölçek raporu. |
| `mesh_node.py` | Robot Core v35.10 — Dağıtık Beyin (Mesh Node): PC + Telefon + ESP32 LAN/UDP Ağ Köprüsü. |
| `net_tools.py` | Robot Core v35.10 — Sıfır bağımlılık yerel ağ, IP, Wi-Fi ve ping araçları. |
| `net_watchdog.py` | Robot Core v35.10 — Net Watchdog: İnternet ve yerel port izleyici (sıfır API). |
| `news_module.py` | Robot Core v35.10 — Aşama 4: Haber Modülü (RSS Çekme, 15 dk Önbellek, Kategoriler & Tek Cümle Özet). |
| `nlu_engine.py` | Robot Core v35.10 — Sıfır API yerel Türkçe NLU (Niyet & Parametre Çıkarıcı). |
| `note_pad.py` | Robot Core v35.10 — Sıfır bağımlılık yerel hızlı not alma, listeleme ve arama. |
| `note_vault.py` | Robot Core v35.10 — Note Vault: Tarih damgalı yerel Markdown not kasası (sıfır API). |
| `observability.py` | Yapılandırılmış JSONL Gözlemlenebilirlik ve Araç Performans Ölçümü. |
| `oled_worker.py` | Robot Core v35.10 — Ayrı Süreçte (Subprocess) Çalışan OLED Gözler (Ses Çakışmasız + Konsol Penceresiz). |
| `perf_profiler.py` | Robot Core v35.10 — Perf Profiler: Yerel komut ve modül yanıt süresi (ms) ölçer (sıfır API). |
| `plugin_forge.py` | Robot Core v35.10 — Plugin Forge: plugins/ klasöründen sıcak yüklenebilir eklenti motoru (sıfır API). |
| `plugins_mgr.py` | Robot Core v35.10 — plugins/ Dinamik Eklenti Sistemi + MCP İstemci Köprüsü. |
| `policy_guard.py` | Robot Core v35.10 — Merkezi Yetki, Onay & Güvenlik Duvarı (Seviye 1/2/3 + JSONL Audit Log, sıfır API). |
| `power_ctrl.py` | Robot Core v35.10 — Sıfır bağımlılık yerel Windows güç ve ekran kontrolü. |
| `proactive_rules.py` | Proaktif asistan, canlı GS maç, F1 yarış ve brifing kuralları. |
| `quick_calc.py` | Robot Core v35.10 — Quick Calc: eval kullanmayan AST tabanlı güvenli hesap makinesi (sıfır API). |
| `quick_hotkey.py` | Robot Core v35.10 — Quick Hotkey: Win32 ctypes global kısayol yöneticisi (Ctrl+Alt+J, sıfır API). |
| `quick_launcher.py` | Robot Core v35.10 — Sıfır bağımlılık hızlı klasör, uygulama ve web başlatıcı. |
| `rag.py` | Robot Core v35.10 — Yerel Ders Notu Hibrit RAG (FTS5 + Binary float32 BLOB Vektör + RRF). |
| `react_loop.py` | Robot Core v35.10 — ReAct Loop: Öz-Eleştirili Çok Turlu Otonom Döngü (LangGraph/AutoGPT tarzı, sıfır API). |
| `reflex_engine.py` | Akıllı refleks ve otomasyon motoru: gece modu, CPU/RAM uyarısı, idle/dönüş takibi. |
| `release_builder.py` | Robot Core v35.10 — Release Builder: Temiz paketleme & sözdizimi/BOM kapısı (sıfır API). |
| `resource_guard.py` | Robot Core v35.10 — Resource Guard: Süreç belleği ve sistem kaynağı bekçisi (sıfır API). |
| `robot_bridge.py` | Robot Core v35.10 — Fiziksel Robot / ESP32 / Sanal OLED Yüz Protokol Köprüsü (sıfır API). |
| `run_all.py` | Robot Core v35.10 — Birleşik Başlatıcı (Launcher) |
| `sandbox_sim.py` | Robot Core v35.10 — Kuru Koşum (Dry-Run) & Senaryo Simülasyon Laboratuvarı (sıfır API). |
| `screen_brain.py` | Robot Core v35.10 — Screen Brain: Aktif pencere başlığı & panodaki hata/traceback yakalayıcı (sıfır API). |
| `screen_tools.py` | Robot Core v35.10 — Sıfır bağımlılık yerel Windows ekran görüntüsü aracı. |
| `secret_scanner.py` | Robot Core v35.10 — Secret Scanner: GitHub öncesi sızıntı/token tarayıcı (sıfır API). |
| `security.py` | Robot Core v35.10 — Güvenlik Modülü (DPAPI, PIN Hash/Lockout, Webhook Lockout, SSRF, Maskeleme, Şifreleme). |
| `self_coder.py` | Robot Core v35.10 — Otonom Kod Doktoru: AST teşhisi, güvenli yedek ve Ollama yama doğrulayıcısı. |
| `self_diag.py` | - |
| `self_heal.py` | Modül bazlı hata bekçisi (Self-Heal / Circuit Breaker) ve teşhis özeti. |
| `semantic_memory.py` | Robot Core v35.10 — Yerel Vektör & Anlamsal Hafıza (Saf Python TF-IDF + Kosinüs Benzerliği, sıfır API). |
| `services.py` | Robot Core v35.10 — Zamanlayıcı (Kilitlenmesiz Pomodoro), SSRF Redirect Koruması, Spor/F1 Alarmları, Sahneler,  |
| `settings.py` | Robot Core v35.10 — Merkezi Yapılandırma, Durum, Günlükleme, Ayar Kalıcılığı, QR, Matematik & Sistem Yardımcıla |
| `silent_error_hunter.py` | Robot Core v35.10 — Silent Error Hunter: Yutulan hata (except: pass) avcısı (sıfır API). |
| `single_instance.py` | Robot Core v35.10 — Single Instance: Aynı anda iki Jarvis çalışmasını önleyen PID kilidi. |
| `snapshot_mgr.py` | Yama Öncesi Otomatik Snapshot ve Güvenli Geri Yükleme (Rollback) Sistemi. |
| `sports_live.py` | API-Sports canlı veri çekici (Galatasaray Futbol + Formula 1, kota korumalı önbellek & thread-safe). |
| `streaming_tts.py` | Gerçek Zamanlı Streaming Yanıt -> Cümle Bazlı TTS Kuyruğu. |
| `sys_monitor.py` | Robot Core v35.10 — Yerel Sistem & Donanım İzleme (CPU, RAM, Disk, Pil). |
| `task_scheduler.py` | Robot Core v35.10 — Task Scheduler: Hafif yerel saat/aralık zamanlayıcı (sıfır API). |
| `telegram_bridge.py` | Robot Core v35.10 — Sıfır bağımlılık Telegram Bot uzaktan bildirim & komut köprüsü. |
| `telemetry_api.py` | Robot Core v35.10 — Web/Mobil panel için canlı telemetri toplayıcı + tek tık rutin API yardımcısı. |
| `test_asama2.py` | Robot Core v35.10 — Aşama 2 Güvenlik ve Birim Doğrulama Test Paketi. |
| `test_asama3_rag.py` | Robot Core v35.10 — Aşama 3 Birim Testleri (settings, security ve rag.py float32 BLOB). |
| `test_asama4.py` | Robot Core v35.10 — Aşama 4 Birim Test Paketi (Dış bağımlılık / internet gerektirmez). |
| `test_ecosystem.py` | Bugün eklenen tüm yerel ekosistem modüllerinin derleme ve router entegrasyon testi. |
| `test_suite.py` | Jarvis / Robot Core otomatik doğrulama test paketi. |
| `time_machine.py` | Robot Core v35.10 — Proje Zaman Makinesi (Snapshot / Diff / Rollback, sıfır API). |
| `timer_reminder.py` | Robot Core v35.10 — Sıfır bağımlılık yerel geri sayım sayacı ve hatırlatıcı. |
| `tool_schema.py` | Standart Tool Şeması ve Otomatik Argüman Doğrulama (Bağımsız / Pydantic gerektirmez). |
| `vision_capture.py` | Ekran görüntüsü yakalama ve Vision API için küçültme/hazırlama modülü. |
| `vision_operator.py` | Robot Core v35.10 — Yerel Ekran, Fare ve Klavye Otomasyon Ajanı (Win32 ctypes, sıfır API). |
| `voice_context.py` | Robot Core v35.10 — Aşama 4: Bağlam Duyarlı Ses Tanıma (Context-Aware Voice Normalization). |
| `voice_persona.py` | Robot Core v35.10 — Duygu Tonlu & Bağlama Duyarlı Ses Katmanı (sıfır API). |
| `wake_word.py` | Robot Core v35.10 — Sıfır API yerel sesli uyandırma (wake word) ve dinleme kancası. |
| `web_server.py` | Robot Core v35.10 — PWA & Komuta Merkezi HTTP Sunucusu (Aşama 4: SSE Kararlılığı + PWA Service Worker + /api/he |
| `window_ctrl.py` | Robot Core v35.10 — Sıfır bağımlılık yerel Windows pencere yönetimi. |
| `workflow_dag.py` | Robot Core v35.10 — Workflow DAG (Mini n8n): Dallanmalı IF/ELSE & Retry İş Akışı Motoru (sıfır API). |
| `workspace_graph.py` | Robot Core v35.10 — AST tabanlı Proje Mimari, Bağımlılık & Sağlık Haritacısı. |
| `yedek_al.py` | - |
