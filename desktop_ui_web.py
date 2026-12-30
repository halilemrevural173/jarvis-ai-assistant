# -*- coding: utf-8 -*-
"""Robot Core v35.10 — pywebview Masaüstü Arayüzü (Tkinter yerine)."""

import json
import threading
import time
import webview

from settings import (
    ASSISTANT_NAME, HTTP_PORT,
    get_state, set_state, log_event,
)
from security import issue_web_session_token
def stop_global_hotkey_listener():
    """Tkinter modülünü zorunlu yüklemeden kapanış uyumluluğu sağlar."""
    try:
        import sys
        mod = sys.modules.get("desktop_ui")
        if mod and hasattr(mod, "stop_global_hotkey_listener"):
            mod.stop_global_hotkey_listener()
    except Exception:
        pass


class DesktopApi:
    """JS -> Python köprüsü (window.pywebview.api.*)."""

    def __init__(self, window_ref, live_mgr):
        self._win_ref = window_ref
        self._live_mgr = live_mgr
        self._on_top = False

    def minimize(self):
        w = self._win_ref[0]
        if w:
            w.minimize()

    def toggle_on_top(self):
        w = self._win_ref[0]
        if not w:
            return self._on_top
        self._on_top = not self._on_top
        w.on_top = self._on_top
        return self._on_top

    def estop(self):
        set_state("interrupt_speech", True)
        return {"ok": True}

    def start_live(self):
        return self._live_mgr.start()

    def close_app(self):
        set_state("running", False)
        set_state("interrupt_speech", True)
        w = self._win_ref[0]

        def _destroy_window():
            try:
                if w:
                    w.destroy()
            except Exception as exc:
                log_event(f"[UI] Pencere kapatma uyarısı: {exc}")

        t = threading.Timer(0.12, _destroy_window)
        t.daemon = True
        t.start()
        return {"ok": True}


def run_desktop_ui(memory, suite, live_mgr, tools: list):
    tok = issue_web_session_token(client_ip="127.0.0.1", user_agent="pywebview-desktop")
    win_ref = [None]
    api = DesktopApi(win_ref, live_mgr)

    url = f"http://127.0.0.1:{HTTP_PORT}/desktop"
    window = webview.create_window(
        title=f"{ASSISTANT_NAME} Komuta Merkezi",
        url=url,
        js_api=api,
        width=980,
        height=640,
        min_size=(680, 460),
        frameless=False,
        easy_drag=True,
        on_top=False,
        background_color="#090d16",
    )
    win_ref[0] = window

    def _on_loaded():
        # Masaüstü penceresi localhost token'ını otomatik alır (PIN ekranı atlanır)
        try:
            tok_js = json.dumps(tok)
            window.evaluate_js(f"window.__JARVIS_TOKEN = {tok_js}; if (window.onDesktopReady) window.onDesktopReady();")
        except Exception as exc:
            log_event(f"[UI] Token aktarım hatası: {exc}")

    def _focus_watcher():
        last_seq = int(get_state("focus_window_req") or 0)
        while get_state("running"):
            cur = int(get_state("focus_window_req") or 0)
            if cur != last_seq:
                last_seq = cur
                try:
                    window.restore()
                except Exception:
                    pass
            time.sleep(0.35)

    window.events.loaded += _on_loaded
    threading.Thread(target=_focus_watcher, daemon=True, name="ui-focus-watch").start()

    # Windows'ta Edge WebView2 motorunu kullanır; pencere kapanınca main.py finally bloğu çalışır.
    t0 = time.monotonic()
    ui_err = None
    try:
        webview.start(debug=False)
    except Exception as exc:
        ui_err = exc
        log_event(f"[UI] WebView2 başlatma hatası: {exc}")

    elapsed = time.monotonic() - t0
    log_event(f"[UI] WebView2 döngüsü bitti (elapsed={elapsed:.2f}s, err={ui_err!r}, running={get_state('running')})")
    if get_state("running") and (ui_err is not None or elapsed < 2.0):
        log_event("[UI] WebView2 çok erken kapandı; Tkinter yedeğine geçiliyor.")
        try:
            from desktop_ui import run_tkinter_bar
            run_tkinter_bar(memory, suite, live_mgr, tools)
        except Exception as exc:
            log_event(f"[UI] Tkinter yedek hatası: {exc}")
