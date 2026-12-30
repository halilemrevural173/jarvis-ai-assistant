# Jarvis Mimari Rehberi (`v35.10+`)

Bu belge, Jarvis kod tabanının modüler paket yapısına geçiş iskeletini ve bağımlılık kurallarını tanımlar.

## Paket Katmanları (`jarvis/`)

Geçiş sürecinde geriye dönük uyumluluğu korumak için `jarvis/` altındaki modüller kök `.py` dosyalarını **re-export** eder:

- **`jarvis/core/`** — `settings`, `event_bus`, `intent_bus`, `security`, `policy_guard`, `ai_router`, `local_router`
- **`jarvis/memory/`** — `memory`, `mem_os`, `rag`, `local_rag`, `semantic_memory`
- **`jarvis/tools/`** — `services`, `commands`, `timer_reminder`, `command_alias`, `cron_scheduler`, `task_scheduler`, `plugins_mgr`, `snapshot_mgr`
- **`jarvis/ui/`** — `desktop_ui`, `desktop_ui_web`, `web_server`, `audio`, `wake_word`, `live_mgr`
- **`jarvis/hardware/`** — `oled_worker`, `body_bridge`, `robot_bridge`, `vision_capture`

## CLI ve Araç Betikleri (`scripts/`)

Doğrudan komut satırından çalıştırılan yardımcı araçlar ince sarmalayıcılarla (wrapper) `scripts/` altında toplanmıştır:

- `scripts/build_exe.py` — PyInstaller ile `Jarvis.exe` derleme
- `scripts/chaos_test.py` — Hata/dayanıklılık testi
- `scripts/mcp_check.py` — MCP yapılandırma kontrolü
- `scripts/mcp_notes_server.py` — Notlar MCP sunucusu
- `scripts/yedek_al.py` — Yerel yedekleme aracı

## Döngüsel Import Kuralı (0 Cycle)

Alt modüller (`command_alias`, `cron_scheduler`, `task_scheduler`, `wake_word`) üst yönlendirici olan `local_router.py` dosyasını **doğrudan import etmez**. Tüm niyet (intent) çağrıları sıfır bağımlılıklı `intent_bus.py` (`register_intent_handler` / `dispatch_intent`) üzerinden tersine bağımlılıkla yürütülür.

## Otomatik Mimari Koruma

`test_jarvis_pkg.py` ve `pre_push_check.py` her kontrolde şunları doğrular:
1. UTF-8 BOM yokluğu ve `py_compile`
2. Kök dizinde **0 döngüsel import**
3. `jarvis/` alt paketlerinin yüklenebilirliği ve kök referans eşitliği
4. `scripts/` sarmalayıcılarının geçerliliği