# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Kokpit HUD v2: Canlı İzleme & Tek Tıkla Kontrol Paneli (http://127.0.0.1:8770)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict

HOST = "127.0.0.1"
PORT = 8770
_SERVER: HTTPServer | None = None
_THREAD: threading.Thread | None = None

_HTML = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>Jarvis Kokpit HUD v2</title>
<style>
  body { background:#0b0e14; color:#e6edf3; font-family:Segoe UI,sans-serif; margin:0; padding:24px; }
  h1 { margin:0 0 16px; font-size:22px; color:#58a6ff; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:14px; }
  .card { background:#161b22; border:1px solid #30363d; border-radius:10px; padding:14px; }
  .card h2 { margin:0 0 8px; font-size:14px; color:#8b949e; text-transform:uppercase; }
  pre { margin:0; white-space:pre-wrap; font-size:12px; color:#c9d1d9; }
  .btns { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }
  button { background:#21262d; color:#e6edf3; border:1px solid #30363d; padding:8px 12px; border-radius:8px; cursor:pointer; }
  button:hover { background:#30363d; }
  #msg { margin-top:8px; font-size:13px; color:#3fb950; min-height:18px; }
</style>
</head>
<body>
  <h1>Jarvis Kokpit HUD v2 — Komuta Merkezi</h1>
  <div class="btns">
    <button onclick="act('heartbeat_start')">Kalp Atışı Başlat</button>
    <button onclick="act('heartbeat_stop')">Kalp Atışı Durdur</button>
    <button onclick="act('snapshot')">Snapshot Al</button>
    <button onclick="act('self_coder')">Kod Doktoru</button>
    <button onclick="act('workflow')">Workflow Çalıştır</button>
    <button onclick="refresh()">Yenile</button>
  </div>
  <div id="msg"></div>
  <div class="grid">
    <div class="card"><h2>Hyper Loop (Kalp Atışı)</h2><pre id="loop">-</pre></div>
    <div class="card"><h2>Cortex Engine</h2><pre id="cortex">-</pre></div>
    <div class="card"><h2>Kara Kutu (Flight Recorder)</h2><pre id="flight">-</pre></div>
    <div class="card"><h2>Policy Guard</h2><pre id="policy">-</pre></div>
  </div>
<script>
async function refresh(){
  const r = await fetch('/api/status');
  const d = await r.json();
  document.getElementById('loop').textContent = d.loop || '-';
  document.getElementById('cortex').textContent = d.cortex || '-';
  document.getElementById('flight').textContent = d.flight || '-';
  document.getElementById('policy').textContent = d.policy || '-';
}
async function act(name){
  const r = await fetch('/api/action?name=' + encodeURIComponent(name), {method:'POST'});
  const d = await r.json();
  document.getElementById('msg').textContent = d.result || '';
  refresh();
}
refresh();
setInterval(refresh, 3000);
</script>
</body>
</html>
"""


def _collect_status() -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, mod, fn in [
        ("loop", "hyper_loop", "format_loop_status"),
        ("cortex", "cortex_engine", "format_cortex_report"),
        ("flight", "flight_recorder", "format_flight_report"),
        ("policy", "policy_guard", "format_policy_status"),
    ]:
        try:
            out[key] = getattr(__import__(mod), fn)()
        except Exception as exc:
            out[key] = f"Modül okunamadı: {exc}"
    return out


def _run_action(name: str) -> str:
    act = (name or "").strip().lower()
    if act == "heartbeat_start":
        return __import__("hyper_loop").start_loop()
    if act == "heartbeat_stop":
        return __import__("hyper_loop").stop_loop()
    if act == "snapshot":
        return __import__("time_machine").create_snapshot("hud_v2")[1]
    if act == "self_coder":
        return __import__("self_coder").scan_all_python()
    if act == "workflow":
        return __import__("workflow_dag").run_workflow("sistem_check")
    return f"Bilinmeyen aksiyon: {act}"


class _HUDHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.startswith("/api/status"):
            data = json.dumps(_collect_status(), ensure_ascii=False).encode("utf-8")
            self._send(200, data, "application/json; charset=utf-8")
        else:
            self._send(200, _HTML.encode("utf-8"), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        if self.path.startswith("/api/action"):
            name = ""
            if "name=" in self.path:
                name = self.path.split("name=", 1)[1].split("&", 1)[0]
            try:
                res = _run_action(name)
            except Exception as exc:
                res = f"Hata: {exc}"
            data = json.dumps({"ok": True, "result": res}, ensure_ascii=False).encode("utf-8")
            self._send(200, data, "application/json; charset=utf-8")
        else:
            self._send(404, b"{}", "application/json")


def start_hud() -> str:
    global _SERVER, _THREAD
    if _THREAD and _THREAD.is_alive():
        return f"Kokpit HUD v2 zaten çalışıyor: http://{HOST}:{PORT}"
    try:
        _SERVER = HTTPServer((HOST, PORT), _HUDHandler)
        _THREAD = threading.Thread(target=_SERVER.serve_forever, daemon=True, name="JarvisCockpitHUDv2")
        _THREAD.start()
        return f"Kokpit HUD v2 başlatıldı: http://{HOST}:{PORT}"
    except Exception as exc:
        return f"Kokpit HUD v2 başlatılamadı: {exc}"


def format_hud_status() -> str:
    alive = bool(_THREAD and _THREAD.is_alive())
    return (
        "Kokpit HUD v2 Durumu:\n"
        f"- Adres: http://{HOST}:{PORT}\n"
        f"- Sunucu: {'AKTİF' if alive else 'PASİF (başlatmak için start_hud())'}\n"
        "- Butonlar: Kalp Atışı Başlat/Durdur, Snapshot, Kod Doktoru, Workflow"
    )


if __name__ == "__main__":
    print(format_hud_status())