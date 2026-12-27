# Robot Core — Değişiklik Özeti

### v35.7 H?zl? Kazan?mlar (27.12.2026)
- `memory_compact.py`, `proactive_rules.py` ve `commands.py` i?indeki T?rk?e karakter (`?`) bozulmalar? UTF-8 ile temizlendi.
- `self_diag.py` do?rudan `/hata_raporu` komutuyla `commands.py` i?ine ba?land?.
- Ana dizindeki `.bak`/`.bak_enc` dosyalar? `_arsiv_yedek/` alt?na ta??nd?.

## v35.7 — Aşama 2 (Güvenlik Sertleştirmesi, Kalıcı Oturumlar, Merkezi Modeller & Test)

Aşama 2 kapsamında `asama2` klasörüne **`asama2_guvenlik_guncelle.py`**, **`test_asama2.py`**, güncel **`.gitignore`**, **`.env.example`**, **`README.md`** ve **`DEGISIKLIKLER.md`** eklendi. Tüm değişiklikler `python asama2_guvenlik_guncelle.py --apply` ile girinti/encoding bozulmadan ve idempotent biçimde uygulanır:

- **`config.py`:**
  - Varsayılan zayıf `WEB_PANEL_PIN = "1405"` kaldırıldı; `JARVIS_WEB_PIN` boşsa CSPRNG ile 6 haneli rastgele PIN üretilir ve yalnızca PBKDF2-SHA256 (200.000 iterasyon) + 16 bayt salt değeri `auth_state.json` dosyasına yazılır (`is_weak_pin()` kontrolü eklendi).
  - Web oturum belirteçleri SHA-256 özeti olarak saklanacak şekilde `bind_session_store()`, `cleanup_expired_web_sessions()` ve `revoke_web_session_token()` eklendi.
  - `/api/webhook` brute-force saldırılarına karşı `check_webhook_lockout()` ve `record_webhook_result()` eklendi (5 dakikada 10 hatalı denemede 5 dk kilit).
  - `GEMINI_FAST_MODELS` ve `NEURO_MODEL` sabitleri merkezileştirildi; `WS_ALLOW_UNAUTH_LAN` ve `AUTH_STATE_FILE` eklendi.
  - `mask_sensitive_text()` genişletildi (`sk-`, `ghp_`/`github_pat_`, `xox*`, `ya29.`, `Bearer`, `KEY=VALUE`, URL `?token=`/`api_key=`, boşluklu TR IBAN, 13-19 haneli kart no).
  - `format_for_natural_tts()` düzeltildi: URL dönüşümü biçimlendirme temizliğinden önceye alındı; tarihler (`26.12.2026`), sürümler (`v35.6`) ve çok noktalı ifadeler ondalık dönüşümünden korundu; `>=`/`<=`/`!=` ve LaTeX çarpım/artı-eksi sembolleri eklendi.
  - `is_safe_public_url()` sertleştirildi: kontrol karakteri ve kullanıcı/parola içeren URL reddi, güvenli port listesi (`80, 443, 8080, 8443`), IPv4-mapped IPv6 açılımı, CGNAT (`100.64.0.0/10`), `ip.is_global` ve doğrudan IP literali kontrolü.
- **`memory.py`:**
  - Kalıcı `web_sessions(token_hash, created_at, expires_at, client_ip, user_agent)` tablosu ve indeks eklendi (`save_web_session`, `has_valid_web_session`, `revoke_web_session`, `cleanup_expired_web_sessions`).
  - `MemoryManager.__init__()` içinde `config.bind_session_store(self)` bağlandı.
  - `add_fact()` içinde `mask_sensitive_text()` koruması eklendi.
- **`web_server.py`:**
  - `Content-Security-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` ve API JSON yanıtlarında `Cache-Control: no-store` başlıkları eklendi.
  - `_check_origin()` sıkılaştırıldı (`Origin: null` reddi, `Sec-Fetch-Site: cross-site` reddi ve `Referer` doğrulaması).
  - `jarvis_sid` çerezi `SameSite=Strict` (HTTPS arkasında `Secure`) yapıldı ve `POST /api/logout` uç noktası eklendi.
  - `/api/webhook` için lockout koruması bağlandı.
  - `/api/upload_file` yol doğrulaması `os.path.commonpath` ile değiştirildi ve tehlikeli çalıştırılabilir uzantılar engellendi.
  - `/api/send_to_pc` içinde kontrol karakteri ve kullanıcı/parola bilgili URL reddi eklendi.
- **`ai_router.py` & `services.py`:**
  - Sabit `"gemini-3.5-flash-lite"` / `"gemini-3.1-flash-lite"` referansları `config.GEMINI_FAST_MODELS` ve `config.NEURO_MODEL` ile değiştirildi.
- **`body_bridge.py`:**
  - `WS_AUTH_TOKEN` boşken uzak LAN/WAN WebSocket bağlantıları engellendi (yalnızca loopback veya `JARVIS_WS_ALLOW_UNAUTH_LAN=1`).
- **`main.py` & `.gitignore` / `.env.example`:**
  - `main.py` açılışta süresi dolan oturumları temizler ve otomatik üretilen rastgele PIN'i yalnızca konsolda bir kez gösterir (dosya loglarına yazmaz).
  - `.gitignore` içine `auth_state.json` / `auth_state.json.tmp` eklendi; `.env.example` içine `JARVIS_WS_ALLOW_UNAUTH_LAN` eklendi ve varsayılan `1405` boşaltıldı.
- **Sürüm Birleştirme & Test:**
  - Tüm `.py` modül başlıkları, `config.APP_VERSION`, `run_all.py` ve `web/*.html` başlıkları `v35.6`'e yükseltilir.
  - `test_asama2.py` ile statik kontroller, zayıf PIN tespiti, lockout, maskeleme, TTS, SSRF, SQLite SHA-256 oturum kalıcılığı ve `add_fact` maskelemesi dış bağımlılıksız test edilir.

---

## v35.3 — Aşama 1 (Proje Hijyeni, Kurulum ve Sürüm Birleştirme)

- **Kaynak kod / çalışma zamanı ayrımı:** `__pycache__/`, `gunlukler/`, `yedekler/`, `*.bak`, `robot_error.log`, `robot_memory.db`, `robot_settings.json` ve `secrets.dpapi` ayrıştırıldı; `.gitignore` oluşturuldu.
- **Eksik proje/kurulum dosyaları:** `requirements.txt`, `.env.example`, `README.md` ve `DEGISIKLIKLER.md` eklendi.
- **Sürüm birleştirme:** `main.py` ve `run_all.py` `v35.3`'e güncellendi; diğer modüller ve HTML başlıkları için `asama1_surum_guncelle.py` eklendi.

---

## v35.2 — Hata Düzeltme Özeti

1. **`config.py`:** Tüm yollar `BASE_DIR`'e sabitlendi, `is_safe_public_url()` ilk özel-ağ SSRF kontrolü eklendi, 64-bit `acquire_single_instance_mutex()` düzeltildi, `load_or_init_dpapi_keys()` boş önbellek hatası giderildi, PowerShell pano çağrılarına `CREATE_NO_WINDOW` eklendi.
2. **`audio.py`:** Sessiz modda `play_earcon()` bip sızıntısı kapatıldı, `pygame.mixer.music.unload()` `finally:` bloğuna taşındı, sentez iptali ve geçici dosya temizliği düzeltildi.
3. **`live_mgr.py`:** `_state_lock`, 2.0 sn mikrofon emniyet kilidi, mute tampon tahliyesi, `STREAM_CLOSED` tespiti ve en fazla 3 kez yeniden bağlanma eklendi.
4. **`web_server.py`:** Temel güvenlik başlıkları, `Origin`/`Host` CSRF kontrolü, `/api/upload_file` path traversal koruması, 20 MB gövde sınırı (`413`), SSE `?token=` kısıtlaması ve Windows `OSError` bastırması eklendi.
5. **`services.py`:** Pomodoro deadlock düzeltildi, `_exam_gen` sayacı, daemon hatırlatıcı seslendirme, `_SafeRedirectHandler` (30x SSRF), nöroendokrin kilit kopyalama ve MD->HTML `html.escape()` eklendi.
6. **`memory.py`:** WAL-duyarlı atomik yedek + `PRAGMA integrity_check`, `reopen_from_backup()` doğrulaması, şifresiz geçici zip temizliği ve `zettel_fts` DELETE tetikleyicisi eklendi.
7. **`desktop_ui.py`:** Dosya sonundaki yarım `pas` satırı `pass` yapıldı, UTF-8 iğne ikonu ve `run_prompt()` istisna yakalaması düzeltildi.
8. **`commands.py`, `body_bridge.py`, `rag.py`, `ai_router.py`:** `/json_incele` tırnak temizliği, `move_history` `state_lock` koruması, güvenli RAG yeniden indeksleme ve `generate_stream()` ilk bağlantı zaman aşımı koruması eklendi.
