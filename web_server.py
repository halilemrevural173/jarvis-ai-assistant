# -*- coding: utf-8 -*-
"""Robot Core v35.10 — PWA & Komuta Merkezi HTTP Sunucusu (Aşama 4: SSE Kararlılığı + PWA Service Worker + /api/health + /api/qr + /desktop + Güvenli Hata Yakalama)."""

import os
import io
import re
import json
import base64
import secrets
import threading
import webbrowser
import urllib.parse
from datetime import datetime
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from google.genai import types

import settings
from settings import (
    BASE_DIR, RESOURCE_DIR, HAS_PIL, WS_HOST, HTTP_PORT, ASSISTANT_NAME, ENABLE_PC_CONTROL,
    EYE_MOODS, UPLOADS_DIR, WEBHOOK_TOKEN, TR_TZ,
    get_state, set_state, log_event, tr_lower, save_settings_atomic,
    get_editable_settings, apply_editable_settings, read_os_clipboard,
    write_os_clipboard, get_local_ip, get_recent_logs, pop_ui_alerts,
    generate_qr_matrix, _sse_lock, _sse_clients,
)
from security import (
    verify_pin_with_lockout, issue_web_session_token, validate_web_session_token,
    revoke_web_session_token, check_webhook_lockout, record_webhook_result,
)
from ai_router import ai_router
from audio import speak
from services import (
    safe_kill_process, append_quick_note_line, pc_touchpad_action,
    pc_presentation_key, list_open_windows_win, fetch_pc_system_stats,
    get_spotify_track, send_media_key, parse_receipt_json,
    parse_voice_note_and_route, run_scene,
)
from commands import process_user_message, get_all_commands_with_plugins

if HAS_PIL:
    from PIL import ImageGrab

_LOCAL_WEB_DIR = os.path.join(BASE_DIR, "web")
WEB_DIR = _LOCAL_WEB_DIR if os.path.isdir(_LOCAL_WEB_DIR) else os.path.join(RESOURCE_DIR, "web")
APP_VERSION = settings.APP_VERSION

PWA_MANIFEST_JSON = json.dumps({
    "name": f"{ASSISTANT_NAME} Kontrol Paneli",
    "short_name": ASSISTANT_NAME,
    "start_url": "/",
    "display": "standalone",
    "background_color": "#090d16",
    "theme_color": "#090d16",
    "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}],
}, ensure_ascii=False)

PWA_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
    '<rect width="128" height="128" rx="28" fill="#090d16"/>'
    '<rect x="24" y="42" width="30" height="44" rx="12" fill="#00ebff"/>'
    '<rect x="74" y="42" width="30" height="44" rx="12" fill="#00ebff"/></svg>'
)

SW_JS = (
    f"const CACHE='jarvis-shell-{settings.APP_VERSION.replace('.', '-')}';"
    "const SHELL=['/','/command','/desktop','/i18n_ui.js','/manifest.json','/icon.svg'];"
    "self.addEventListener('install',e=>{"
    "e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL).catch(()=>{})).then(()=>self.skipWaiting()));"
    "});"
    "self.addEventListener('activate',e=>{"
    "e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));"
    "});"
    "self.addEventListener('fetch',e=>{"
    "const u=new URL(e.request.url);"
    "if(e.request.method!=='GET'||u.origin!==self.location.origin||u.pathname.startsWith('/api/'))return;"
    "e.respondWith(fetch(e.request).then(r=>{"
    "if(r&&r.ok&&SHELL.includes(u.pathname)){const cp=r.clone();caches.open(CACHE).then(c=>c.put(e.request,cp)).catch(()=>{});}"
    "return r;"
    "}).catch(()=>caches.match(e.request)));"
    "});"
)


def _read_web_asset(filename: str) -> bytes:
    web_root = os.path.realpath(WEB_DIR)
    target = os.path.realpath(os.path.join(web_root, filename))
    if os.path.commonpath([web_root, target]) != web_root:
        raise FileNotFoundError(filename)
    with open(target, "rb") as f:
        return f.read()


def _render_qr_svg(text: str, box_size: int = 8, border: int = 4) -> bytes:
    """settings.generate_qr_matrix çıktısını bağımlılıksız, taranabilir SVG'ye çevirir."""
    mat = generate_qr_matrix(text)
    size = len(mat)
    dim = (size + border * 2) * box_size
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" width="{dim}" height="{dim}" shape-rendering="crispEdges">',
        f'<rect width="{dim}" height="{dim}" fill="#ffffff"/>',
        '<path fill="#000000" d="',
    ]
    for r, row in enumerate(mat):
        y = (r + border) * box_size
        for c, val in enumerate(row):
            if val:
                x = (c + border) * box_size
                parts.append(f"M{x},{y}h{box_size}v{box_size}h-{box_size}z")
    parts.append('"/></svg>')
    return "".join(parts).encode("utf-8")


class _QuietThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError)):
            return
        if isinstance(exc, OSError) and getattr(exc, "winerror", None) in (10053, 10054, 10058):
            return
        log_event(f"[HTTP] İstek hatası ({client_address}): {exc}")




def _build_auto_briefing(memory) -> str:
    parts = []
    w = get_state("last_weather_summary") or ""
    if w:
        parts.append(f"Hava: {w}")
    try:
        tasks = memory.get_tasks(include_done_today=False)
        if tasks:
            parts.append(f"{len(tasks)} açık görevin var")
    except Exception:
        pass
    try:
        due = len(memory.due_srs_cards(50))
        if due > 0:
            parts.append(f"{due} tekrar kartı bekliyor")
    except Exception:
        pass
    try:
        from sports_live import fetch_f1_next_race
        f1 = fetch_f1_next_race()
        if f1 and f1.get("competition"):
            parts.append(f"Sıradaki F1: {f1['competition']} ({f1.get('type','')})")
    except Exception:
        pass
    return ". ".join(parts) if parts else ""

def _start_proactive_alert_loop(memory, suite) -> None:
    """ProactiveRuleEngine uyarilarini (canli mac olaylari + brifing dahil) 30 sn'de bir UI ve sese aktarir."""
    try:
        from proactive_rules import ProactiveRuleEngine
        from settings import push_ui_alert
    except Exception as _imp_err:
        log_event(f"[PROACTIVE] Yuklenemedi: {_imp_err}")
        return

    engine = ProactiveRuleEngine()
    briefing_built_slots = set()
    _last_match_ts = [0.0]
    _cached_live_match = [None]

    def _loop():
        import time as _time
        while get_state("running"):
            try:
                pomo_rem = None
                if hasattr(suite, "pomo_end_ts") and suite.pomo_end_ts:
                    pomo_rem = int(suite.pomo_end_ts - _time.time())
                pending_rev = 0
                try:
                    pending_rev = len(memory.due_srs_cards(50))
                except Exception:
                    pass
                gs_min = get_state("gs_match_in_min")
                live_match = get_state("live_match_state")
                if not isinstance(live_match, dict):
                    now_ts = _time.time()
                    if now_ts - _last_match_ts[0] >= 120.0:
                        _last_match_ts[0] = now_ts
                        try:
                            from sports_live import fetch_gs_live_match
                            _cached_live_match[0] = fetch_gs_live_match()
                        except Exception:
                            _cached_live_match[0] = None
                    live_match = _cached_live_match[0]
                briefing_ready = get_state("briefing_ready")
                if not briefing_ready:
                    now_tr = datetime.now(TR_TZ)
                    slot_key = f"{now_tr.strftime('%Y-%m-%d')}:{now_tr.hour}"
                    if now_tr.hour in (8, 22) and slot_key not in briefing_built_slots:
                        briefing_built_slots.add(slot_key)
                        briefing_ready = _build_auto_briefing(memory)
                alerts = engine.evaluate(
                    pomo_remaining_sec=pomo_rem,
                    gs_match_in_min=gs_min if isinstance(gs_min, int) else None,
                    pending_reviews=pending_rev,
                    live_match=live_match if isinstance(live_match, dict) else None,
                    f1_session=get_state("f1_session_state") if isinstance(get_state("f1_session_state"), dict) else None,
                    briefing_ready=briefing_ready if isinstance(briefing_ready, str) and briefing_ready.strip() else None,
                )
                for al in alerts:
                    push_ui_alert(f"{al['title']}: {al['message']}", level=al.get("level", "info"))
                    if al.get("mood") and bool(get_state("oled_eyes_enabled")):
                        norm_mood = settings.normalize_eye_mood(al["mood"])
                        if norm_mood in EYE_MOODS:
                            set_state("eye_mood", norm_mood)
                    if al.get("speak") and not bool(get_state("silent_mode")):
                        threading.Thread(target=speak, args=(f"{al['title']}. {al['message']}", True), daemon=True).start()
            except Exception as _loop_err:
                log_event(f"[PROACTIVE] Kontrol hatasi: {_loop_err}")
            _time.sleep(30)

    threading.Thread(target=_loop, daemon=True, name="proactive-alerts").start()

def _run_locked_diag_report(client_ip: str, pin: str) -> tuple[bool, int, dict]:
    """PIN korumalı (brute-force kilitli) regresyon tanılama çalıştırır."""
    ok_pin, reason = verify_pin_with_lockout(client_ip, str(pin or "").strip())
    if not ok_pin:
        return False, 401, {"ok": False, "error": reason}
    try:
        import pre_push_check
        errors = pre_push_check.check_regressions()
        return True, 200, {
            "ok": len(errors) == 0,
            "error_count": len(errors),
            "errors": errors,
            "summary": "TUM REGRESYON TESTLERI GECTI." if not errors else f"{len(errors)} regresyon hatasi: " + " | ".join(errors[:5]),
        }
    except Exception as exc:
        return False, 500, {"ok": False, "error": f"Tanılama çalıştırılamadı: {exc}"}


def start_web_server(memory, suite, live_mgr, tools: list) -> ThreadingHTTPServer:
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _add_security_headers(self, no_store: bool = False):
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
                "object-src 'none'; frame-ancestors 'none'; base-uri 'self'",
            )
            if no_store:
                self.send_header("Cache-Control", "no-store")

        def _json(self, data: dict, status: int = 200):
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self._add_security_headers(no_store=True)
            self.end_headers()
            self.wfile.write(raw)

        def _body(self, max_bytes: int = 20 * 1024 * 1024):
            """(dict, error_status) döndürür; boyut sınırı aşılırsa (None, 413)."""
            try:
                ln = int(self.headers.get("Content-Length", 0) or 0)
            except (TypeError, ValueError):
                return {}, 0
            if ln <= 0:
                return {}, 0
            if ln > max_bytes:
                return None, 413
            try:
                parsed = json.loads(self.rfile.read(ln).decode("utf-8"))
                return (parsed if isinstance(parsed, dict) else {}), 0
            except (json.JSONDecodeError, UnicodeDecodeError):
                return {}, 0

        def _client_ip(self) -> str:
            return self.client_address[0] if self.client_address else "unknown"

        def _extract_token(self, allow_query: bool = False) -> str:
            hdr_tok = self.headers.get("X-Session-Token", "").strip()
            if not hdr_tok:
                auth_hdr = self.headers.get("Authorization", "").strip()
                if auth_hdr.lower().startswith("bearer "):
                    hdr_tok = auth_hdr[7:].strip()
            if hdr_tok:
                return hdr_tok
            if allow_query:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                qs_tok = (qs.get("token") or [""])[0].strip()
                if qs_tok:
                    return qs_tok
            for part in self.headers.get("Cookie", "").split(";"):
                p = part.strip()
                if p.startswith("jarvis_sid="):
                    return p.split("=", 1)[1].strip()
            return ""

        def _check_origin(self) -> bool:
            """Cookie tabanlı CSRF saldırılarına karşı Origin, Referer ve Sec-Fetch-Site doğrular."""
            host = (self.headers.get("Host") or "").strip().lower()
            origin = (self.headers.get("Origin") or "").strip()
            if origin == "null":
                return False
            if origin:
                if not host:
                    return False
                try:
                    o_host = (urllib.parse.urlparse(origin).netloc or "").strip().lower()
                    return bool(o_host) and (o_host == host)
                except Exception:
                    return False
            fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if fetch_site == "cross-site":
                return False
            referer = (self.headers.get("Referer") or "").strip()
            if referer and host:
                try:
                    r_host = (urllib.parse.urlparse(referer).netloc or "").strip().lower()
                    if r_host and r_host != host:
                        return False
                except Exception:
                    return False
            return True

        def _auth(self, allow_query: bool = False) -> bool:
            if validate_web_session_token(self._extract_token(allow_query=allow_query)):
                return True
            self._json({"error": "Oturum gerekli"}, 401)
            return False

        def _auth_webhook(self) -> bool:
            ip = self._client_ip()
            allowed, lock_msg = check_webhook_lockout(ip)
            if not allowed:
                self._json({"error": lock_msg}, 429)
                return False
            tok = self.headers.get("X-Webhook-Token", "").strip() or self._extract_token(allow_query=False)
            if WEBHOOK_TOKEN and tok and secrets.compare_digest(tok, WEBHOOK_TOKEN):
                record_webhook_result(ip, True)
                return True
            if validate_web_session_token(tok):
                record_webhook_result(ip, True)
                return True
            record_webhook_result(ip, False)
            self._json({"error": "Webhook yetkisiz (JARVIS_WEBHOOK_TOKEN veya oturum gerekli)."}, 401)
            return False

        def _send_bytes(self, raw: bytes, content_type: str, status: int = 200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self._add_security_headers()
            self.end_headers()
            self.wfile.write(raw)

        def _serve_asset(self, filename: str, content_type: str):
            try:
                return self._send_bytes(_read_web_asset(filename), content_type)
            except FileNotFoundError:
                return self._json({"error": f"Web dosyası bulunamadı: {filename}"}, 404)
            except Exception as exc:
                log_event(f"[HTTP] Asset okuma hatası ({filename}): {exc}")
                return self._json({"error": "Web dosyası okunamadı."}, 500)

        def do_GET(self):
            try:
                self._handle_get()
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError):
                pass
            except OSError as exc:
                if getattr(exc, "winerror", None) not in (10053, 10054, 10058):
                    log_event(f"[HTTP-GET] OS hatası ({self.path}): {exc}")
            except Exception as exc:
                log_event(f"[HTTP-GET] Beklenmeyen hata ({self.path}): {exc}")
                try:
                    self._json({"error": "Sunucu hatası"}, 500)
                except Exception:
                    pass

        def _handle_get(self):
            path = urllib.parse.urlparse(self.path).path
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if path == "/api/preferences":
                from profile_config import get_preferences
                return self._json({"ok": True, "preferences": get_preferences()})
            if path == "/api/health":
                return self._json({"ok": True, "version": APP_VERSION, "running": bool(get_state("running"))})
            if path == "/api/self_heal":
                if not self._auth():
                    return
                from self_heal import get_health_report
                return self._json({"ok": True, **get_health_report()})
            if path == "/api/esp32":
                if not self._auth(allow_query=True):
                    return
                from esp32_protocol import build_state_packet, pop_commands
                return self._json({"ok": True, "state": build_state_packet(), "commands": pop_commands()})
            if path == "/api/qr":
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                custom_text = (qs.get("text") or [""])[0].strip()
                if custom_text:
                    if not self._auth(allow_query=True):
                        return
                    qr_payload = custom_text
                else:
                    qr_payload = f"http://{get_local_ip()}:{HTTP_PORT}"
                if len(qr_payload) > 512:
                    return self._json({"error": "QR metni çok uzun (maks. 512 karakter)."}, 400)
                try:
                    svg_bytes = _render_qr_svg(qr_payload)
                    return self._send_bytes(svg_bytes, "image/svg+xml; charset=utf-8")
                except Exception as exc:
                    log_event(f"[HTTP] QR üretim hatası: {exc}")
                    return self._json({"error": f"QR oluşturulamadı: {exc}"}, 500)
            if path == "/manifest.json":
                return self._send_bytes(PWA_MANIFEST_JSON.encode("utf-8"), "application/manifest+json; charset=utf-8")
            if path == "/icon.svg":
                return self._send_bytes(PWA_ICON_SVG.encode("utf-8"), "image/svg+xml")
            if path == "/sw.js":
                return self._send_bytes(SW_JS.encode("utf-8"), "application/javascript; charset=utf-8")
            if path == "/i18n_ui.js":
                return self._serve_asset("i18n_ui.js", "application/javascript; charset=utf-8")
            if path == "/command":
                return self._serve_asset("command.html", "text/html; charset=utf-8")
            if path == "/desktop":
                return self._serve_asset("desktop.html", "text/html; charset=utf-8")
            if path == "/":
                return self._serve_asset("mobile.html", "text/html; charset=utf-8")

            if path == "/api/stream":
                if not self._auth(allow_query=True):
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self._add_security_headers()
                self.end_headers()
                ev_flag = threading.Event()
                client_rec = {"cond": ev_flag, "event": "hello", "seq": int(get_state("session_seq") or 0)}
                with _sse_lock:
                    _sse_clients.append(client_rec)
                try:
                    hello_payload = json.dumps({"event": "hello", "seq": client_rec["seq"], "version": APP_VERSION})
                    self.wfile.write(f"retry: 3000\ndata: {hello_payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while get_state("running"):
                        triggered = ev_flag.wait(timeout=15.0)
                        ev_flag.clear()
                        if not get_state("running"):
                            break
                        if triggered:
                            payload = json.dumps({"event": client_rec["event"], "seq": client_rec["seq"]})
                            self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                        else:
                            self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, OSError):
                    pass
                except Exception:
                    pass
                finally:
                    with _sse_lock:
                        if client_rec in _sse_clients:
                            _sse_clients.remove(client_rec)
                return

            if path == "/api/settings":
                if self._auth():
                    self._json({"ok": True, "settings": get_editable_settings()})
            elif path == "/api/commands":
                if self._auth():
                    self._json({"ok": True, "commands": get_all_commands_with_plugins()})
            elif path == "/api/logs":
                if self._auth():
                    self._json({"ok": True, "logs": get_recent_logs(40)})
            elif path == "/api/media":
                if self._auth():
                    self._json({"ok": True, "track": get_spotify_track()})
            elif path == "/api/dashboard":
                if self._auth():
                    rems = [
                        {"id": r["id"], "message": r["message"], "when": datetime.fromtimestamp(r["trigger_at"], TR_TZ).strftime("%d.%m %H:%M")}
                        for r in memory.get_pending_reminders()[:8]
                    ]
                    self._json({
                        "ok": True,
                        "reminders": rems,
                        "habits": memory.get_habits_list(),
                        "budget": memory.budget_data(30),
                        "exams": memory.get_exam_chart_data(12),
                        "heatmap": memory.get_heatmap_data(84),
                        "weak_topics": memory.get_weak_topics_list(3),
                        "bills": memory.get_upcoming_bills(7),
                    })
            elif path == "/api/state":
                if self._auth():
                    _, msgs = memory.get_context_messages(limit=12)
                    self._json({
                        "model": get_state("active_model"),
                        "mode": get_state("comm_mode"),
                        "mood": get_state("eye_mood"),
                        "profile": get_state("voice_profile"),
                        "speaking": bool(get_state("is_speaking")),
                        "live_active": bool(get_state("live_active")),
                        "pomo": suite.pomo_status(),
                        "weather": get_state("last_weather_summary") or "",
                        "due_srs": len(memory.due_srs_cards(50)),
                        "silent_mode": bool(get_state("silent_mode")),
                        "dnd": bool(settings.dnd_active),
                        "alerts": pop_ui_alerts(),
                        "settings": get_editable_settings(),
                        "tasks": memory.get_tasks(include_done_today=False),
                        "sessions": memory.list_sessions(limit=25),
                        "msgs": msgs,
                    })
            elif path == "/api/screen":
                if not self._auth():
                    return
                if not HAS_PIL:
                    return self._json({"error": "Ekran görüntüsü için Pillow gerekli."}, 501)
                try:
                    img = ImageGrab.grab()
                    buf = io.BytesIO()
                    img.convert("RGB").save(buf, format="JPEG", quality=70)
                    return self._send_bytes(buf.getvalue(), "image/jpeg")
                except Exception as e:
                    return self._json({"error": f"Ekran görüntüsü alınamadı: {e}"}, 500)
            elif path == "/api/pc_clipboard":
                if self._auth():
                    self._json({"ok": True, "text": read_os_clipboard()[:4000]})
            elif path == "/api/windows":
                if self._auth():
                    self._json({"ok": True, "windows": list_open_windows_win()})
            elif path == "/api/sysinfo":
                if self._auth():
                    self._json({"ok": True, "stats": fetch_pc_system_stats()})
            else:
                self._json({"error": "Bulunamadı"}, 404)

        def do_POST(self):
            try:
                self._handle_post()
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError):
                pass
            except OSError as exc:
                if getattr(exc, "winerror", None) not in (10053, 10054, 10058):
                    log_event(f"[HTTP-POST] OS hatası ({self.path}): {exc}")
            except Exception as exc:
                log_event(f"[HTTP-POST] Beklenmeyen hata ({self.path}): {exc}")
                try:
                    self._json({"error": "Sunucu hatası"}, 500)
                except Exception:
                    pass

        def _handle_post(self):
            path = urllib.parse.urlparse(self.path).path
            if path != "/api/webhook" and not self._check_origin():
                return self._json({"error": "Geçersiz Origin (CSRF engellendi)."}, 403)

            b, body_err = self._body()
            if body_err == 413:
                return self._json({"error": "İstek gövdesi çok büyük (maks. 20 MB)."}, 413)

            if path == "/api/preferences":
                from profile_config import save_preferences
                saved = save_preferences(data if isinstance(data, dict) else {})
                return self._json({"ok": True, "preferences": saved})
            if path == "/api/diag":
                _, status_code, payload = _run_locked_diag_report(self._client_ip(), str(b.get("pin", "")))
                return self._json(payload, status_code)

            if path == "/api/auth":
                ok_pin, reason = verify_pin_with_lockout(self._client_ip(), str(b.get("pin", "")))
                if not ok_pin:
                    return self._json({"ok": False, "error": reason}, 401)
                ua = (self.headers.get("User-Agent") or "")[:160]
                tok = issue_web_session_token(client_ip=self._client_ip(), user_agent=ua)
                is_https = (self.headers.get("X-Forwarded-Proto") or "").strip().lower() == "https"
                sec_flag = "; Secure" if is_https else ""
                raw = json.dumps({"ok": True, "token": tok}, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header(
                    "Set-Cookie",
                    f"jarvis_sid={tok}; HttpOnly; SameSite=Strict{sec_flag}; Max-Age=86400; Path=/",
                )
                self.send_header("Content-Length", str(len(raw)))
                self._add_security_headers(no_store=True)
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/logout":
                tok_out = self._extract_token(allow_query=False)
                if tok_out:
                    revoke_web_session_token(tok_out)
                raw = json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Set-Cookie", "jarvis_sid=; HttpOnly; SameSite=Strict; Max-Age=0; Path=/")
                self.send_header("Content-Length", str(len(raw)))
                self._add_security_headers(no_store=True)
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/webhook":
                if not self._auth_webhook():
                    return
                act = tr_lower(str(b.get("action", "command")))
                if act == "scene":
                    return self._json({"ok": True, "reply": run_scene(str(b.get("value", "")), suite)})
                if act == "task" and str(b.get("value", "")).strip():
                    memory.add_task(str(b.get("value", "")).strip())
                    return self._json({"ok": True, "reply": "Görev eklendi."})
                if act == "announce" and str(b.get("value", "")).strip():
                    threading.Thread(target=speak, args=(str(b.get("value", "")), True), daemon=True).start()
                    return self._json({"ok": True, "reply": "Anons gönderildi."})
                cmd_val = str(b.get("value", "") or b.get("text", "")).strip()
                if not cmd_val:
                    return self._json({"ok": False, "error": "Boş webhook komutu."}, 400)
                rep = process_user_message(cmd_val, memory, suite, live_mgr, tools)
                return self._json({"ok": True, "reply": rep})

            if not self._auth():
                return

            if path == "/api/settings":
                updated = apply_editable_settings({}, reset_defaults=True) if b.get("reset") else apply_editable_settings(b.get("settings") if isinstance(b.get("settings"), dict) else b)
                self._json({"ok": True, "settings": updated})
            elif path == "/api/tasks":
                act = tr_lower(str(b.get("action", "")))
                if act == "add" and str(b.get("title", "")).strip():
                    memory.add_task(str(b.get("title", "")).strip())
                elif act == "done":
                    memory.complete_task(str(b.get("id", "")))
                self._json({"ok": True, "tasks": memory.get_tasks(include_done_today=False)})
            elif path == "/api/expense":
                try:
                    amt = float(b.get("amount", 0))
                except (TypeError, ValueError):
                    return self._json({"error": "Geçersiz tutar"}, 400)
                if amt <= 0:
                    return self._json({"error": "Tutar pozitif olmalı"}, 400)
                msg = memory.add_expense(amt, str(b.get("category", "diğer")), str(b.get("note", "")))
                self._json({"ok": True, "msg": msg})
            elif path == "/api/media":
                msg = send_media_key(str(b.get("action", "play_pause")))
                self._json({"ok": True, "msg": msg})
            elif path == "/api/estop":
                set_state("interrupt_speech", True)
                self._json({"ok": True})
            elif path == "/api/mood":
                m = tr_lower(str(b.get("mood", "normal")))
                if m not in EYE_MOODS:
                    return self._json({"ok": False, "error": f"Geçersiz ifade. Seçenekler: {', '.join(EYE_MOODS)}"}, 400)
                set_state("eye_mood", m)
                save_settings_atomic()
                self._json({"ok": True, "mood": get_state("eye_mood")})
            elif path == "/api/pomo":
                act = tr_lower(str(b.get("action", "start")))
                try:
                    mins = max(1, min(240, int(b.get("minutes", 25))))
                except (TypeError, ValueError):
                    mins = 25
                msg = suite.stop_pomodoro() if act == "stop" else suite.start_pomodoro(mins, "Genel")
                self._json({"ok": True, "msg": msg, "pomo": suite.pomo_status()})
            elif path == "/api/note":
                nt = str(b.get("text", "")).strip()
                if nt:
                    append_quick_note_line(nt)
                self._json({"ok": True, "msg": "Not kaydedildi." if nt else "Boş not."})
            elif path == "/api/mode":
                m = str(b.get("mode", "text_text"))
                if m == "live":
                    msg = live_mgr.start()
                    ok_flag = bool(get_state("live_active"))
                    self._json({"ok": ok_flag, "msg": msg, "mode": get_state("comm_mode")})
                elif m in ("text_text", "text_voice"):
                    if get_state("live_active"):
                        live_mgr.stop()
                    set_state("comm_mode", m)
                    set_state("voice_enabled", m == "text_voice" and not bool(get_state("silent_mode")))
                    save_settings_atomic()
                    warn = " (Uyarı: Sessiz mod açık olduğu için ses duyulmaz.)" if (m == "text_voice" and get_state("silent_mode")) else ""
                    self._json({"ok": True, "mode": m, "msg": f"Mod: {m}{warn}"})
                else:
                    self._json({"ok": False, "error": "Geçersiz mod."}, 400)
            elif path == "/api/chat":
                raw_txt = str(b.get("text", "") or "").strip()
                if tr_lower(raw_txt).startswith("/tani"):
                    parts = raw_txt.split(None, 1)
                    pin_arg = parts[1].strip() if len(parts) > 1 else ""
                    _, _, diag_payload = _run_locked_diag_report(self._client_ip(), pin_arg)
                    rep = diag_payload.get("summary") or diag_payload.get("error") or "Tanılama tamamlandı."
                    return self._json({"ok": bool(diag_payload.get("ok")), "reply": rep, "diag": diag_payload})
                rep = process_user_message(raw_txt, memory, suite, live_mgr, tools)
                if rep and get_state("comm_mode") == "text_voice" and not get_state("silent_mode"):
                    threading.Thread(target=speak, args=(rep,), daemon=True).start()
                self._json({"ok": True, "reply": rep})
            elif path == "/api/voice_note":
                try:
                    audio_b = base64.b64decode(b.get("b64", ""), validate=True)
                except Exception:
                    return self._json({"error": "Geçersiz ses verisi"}, 400)
                if not audio_b:
                    return self._json({"error": "Ses verisi boş"}, 400)
                mime = str(b.get("mime", "audio/webm")).split(";")[0].strip() or "audio/webm"
                try:
                    rep = parse_voice_note_and_route(audio_b, mime, memory)
                except Exception as e:
                    rep = f"Sesli not işlenemedi: {e}"
                memory.add_message("user", "[Sesli Not]")
                memory.add_message("model", rep)
                self._json({"ok": True, "reply": rep})
            elif path == "/api/photo":
                try:
                    img_b = base64.b64decode(b.get("b64", ""), validate=True)
                except Exception:
                    return self._json({"error": "Geçersiz görsel verisi"}, 400)
                if not img_b:
                    return self._json({"error": "Görsel verisi boş"}, 400)
                mode = str(b.get("mode", "solve"))
                receipt = None
                try:
                    if mode == "scan":
                        receipt = parse_receipt_json(img_b, "image/jpeg")
                        rep = f"Fiş Analizi -> {receipt['amount']} TL | Kategori: {receipt['category']} | Tarih: {receipt['date'] or '-'}\n{receipt['summary']}"
                    else:
                        pr = "Bu fotoğraftaki yabancı metni doğal Türkçeye çevir." if mode == "translate" else "Bu fotoğraftaki içeriği veya soruyu açık ve net şekilde açıkla."
                        res = ai_router.generate_raw([types.Part.from_bytes(data=img_b, mime_type="image/jpeg"), pr], timeout=22)
                        rep = getattr(res, "text", None) or "İşlenemedi."
                except Exception as e:
                    rep = f"Görsel işleme hatası: {e}"
                memory.add_message("user", f"[Telefon Fotoğraf: {mode}]")
                memory.add_message("model", rep)
                if rep and get_state("comm_mode") == "text_voice" and not get_state("silent_mode"):
                    threading.Thread(target=speak, args=(rep,), daemon=True).start()
                self._json({"ok": True, "reply": rep, "receipt": receipt})
            elif path == "/api/announce":
                txt_a = str(b.get("text", "")).strip()
                if txt_a:
                    threading.Thread(target=speak, args=(f"Anons: {txt_a}", True), daemon=True).start()
                self._json({"ok": True})
            elif path == "/api/touchpad":
                try:
                    dx = int(b.get("dx", 0))
                    dy = int(b.get("dy", 0))
                except (TypeError, ValueError):
                    dx, dy = 0, 0
                pc_touchpad_action(dx, dy, str(b.get("click", "")))
                self._json({"ok": True})
            elif path == "/api/presentation":
                self._json({"ok": True, "msg": pc_presentation_key(str(b.get("action", "next")))})
            elif path == "/api/send_to_pc":
                txt = str(b.get("text", "")).strip()
                if b.get("action") == "clipboard":
                    write_os_clipboard(txt)
                elif txt and ENABLE_PC_CONTROL:
                    candidate = txt if txt.startswith(("http://", "https://")) else "https://" + txt
                    if any(ch in candidate for ch in (chr(13), chr(10), chr(0))):
                        return self._json({"ok": False, "error": "Geçersiz bağlantı karakteri."}, 400)
                    parsed = urllib.parse.urlparse(candidate)
                    if (
                        parsed.scheme.lower() not in ("http", "https")
                        or not parsed.netloc
                        or parsed.username is not None
                        or parsed.password is not None
                    ):
                        return self._json({"ok": False, "error": "Yalnızca geçerli http/https bağlantıları açılabilir."}, 400)
                    webbrowser.open(candidate)
                self._json({"ok": True})
            elif path == "/api/upload_file":
                fname = os.path.basename(str(b.get("filename", "")).strip())
                b64 = str(b.get("data_b64", "")).strip()
                if not fname or not b64:
                    return self._json({"error": "Dosya boş"}, 400)
                safe = re.sub(r"[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ._ -]", "_", fname)[:120].strip(" .")
                if not safe or safe in (".", ".."):
                    return self._json({"error": "Geçersiz dosya adı"}, 400)
                blocked_exts = {
                    ".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".mjs", ".msi",
                    ".scr", ".dll", ".com", ".hta", ".lnk", ".reg",
                    ".pyw", ".wsf", ".jse", ".pif", ".cpl", ".scf", ".msc",
                }
                if os.path.splitext(safe)[1].lower() in blocked_exts:
                    return self._json({"error": "Güvenlik nedeniyle bu dosya uzantısı engellendi."}, 400)
                uploads_root = os.path.realpath(UPLOADS_DIR)
                dest = os.path.realpath(os.path.join(uploads_root, safe))
                try:
                    if os.path.commonpath([uploads_root, dest]) != uploads_root or dest == uploads_root:
                        return self._json({"error": "Geçersiz dosya yolu"}, 400)
                except ValueError:
                    return self._json({"error": "Geçersiz dosya yolu"}, 400)
                if os.path.exists(dest):
                    stem, ext = os.path.splitext(safe)
                    counter = 1
                    while os.path.exists(dest):
                        candidate = f"{stem}_{counter}{ext}"
                        dest = os.path.realpath(os.path.join(uploads_root, candidate))
                        counter += 1
                try:
                    file_bytes = base64.b64decode(b64, validate=True)
                except Exception:
                    return self._json({"error": "Geçersiz dosya verisi"}, 400)
                with open(dest, "wb") as uf:
                    uf.write(file_bytes)
                self._json({"ok": True, "saved": os.path.basename(dest)})
            elif path == "/api/windows_close":
                pname = str(b.get("name", "")).strip()
                msg = ""
                if pname and os.name == "nt":
                    msg = safe_kill_process(pname)
                    if "güvenlik nedeniyle" in msg:
                        return self._json({"ok": False, "error": msg}, 403)
                self._json({"ok": True, "msg": msg})
            elif path == "/api/sessions":
                act = tr_lower(str(b.get("action", "")))
                try:
                    sid = int(b.get("id", 0) or 0)
                except (TypeError, ValueError):
                    sid = 0
                if act == "new":
                    self._json({"ok": True, "id": memory.create_session()})
                elif act == "select" and sid > 0:
                    self._json({"ok": memory.switch_session(sid)})
                elif act == "pin":
                    self._json({"ok": True, "pinned": memory.toggle_pin_session(sid or memory.current_session_id)})
                elif act == "delete":
                    self._json({"ok": memory.delete_session(sid or memory.current_session_id)})
                elif act == "rename" and str(b.get("title", "")).strip():
                    self._json({"ok": memory.rename_session(sid or memory.current_session_id, str(b.get("title", "")))})
                else:
                    self._json({"ok": False, "error": "Geçersiz oturum işlemi"}, 400)
            else:
                self._json({"error": "Bulunamadı"}, 404)

    srv = _QuietThreadingHTTPServer((WS_HOST, HTTP_PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True, name="http-server").start()
    _start_proactive_alert_loop(memory, suite)
    log_event(f"Telefon Kontrol Paneli aktif ({APP_VERSION}): http://{get_local_ip()}:{HTTP_PORT}")
    return srv
