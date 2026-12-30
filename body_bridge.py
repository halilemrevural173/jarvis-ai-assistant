# -*- coding: utf-8 -*-
"""Robot Core v35.10 — ESP32 WebSocket Köprüsü (Aşama 3: Makro İptal Event'i + Telemetri Doğrulama + Thread-Safe)."""

import re
import json
import math
import time
import asyncio
import secrets
import threading
import urllib.parse
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from settings import (
    HAS_WEBSOCKETS, WS_HOST, WS_PORT, WS_AUTH_TOKEN, WS_ALLOW_UNAUTH_LAN, TR_TZ, VALID_MOVE_COMMANDS,
    get_state, set_state, log_event, tr_lower, save_settings_atomic,
    state_lock, app_state, telemetry_lock, telemetry_data, push_ui_alert,
)
import settings as _settings

if HAS_WEBSOCKETS:
    import websockets

_TELEMETRY_RANGES: Dict[str, Tuple[float, float]] = {
    "battery_v": (0.0, 30.0),
    "battery_pct": (0.0, 100.0),
    "wifi_rssi": (-120.0, 0.0),
    "distance_cm": (0.0, 1000.0),
    "light_lux": (0.0, 100000.0),
    "head_yaw": (-180.0, 180.0),
    "head_pitch": (-180.0, 180.0),
}


def _validate_telemetry(data: object) -> Dict[str, float]:
    """ESP32 telemetri paketindeki sayısal alanları tip ve aralık açısından doğrular."""
    if not isinstance(data, dict):
        return {}
    clean: Dict[str, float] = {}
    for key, (lo, hi) in _TELEMETRY_RANGES.items():
        if key not in data:
            continue
        raw = data[key]
        if isinstance(raw, bool):
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(val):
            continue
        if lo <= val <= hi:
            clean[key] = round(val, 2)
    return clean


class RobotBodyBridge:
    def __init__(self):
        self.clients = set()
        self.loop = asyncio.new_event_loop()
        self.seq_id = 0
        self.last_dir = "stop"
        self.lock = threading.Lock()
        self._stop_timer: Optional[threading.Timer] = None
        self._macro_cancel = threading.Event()
        self._macro_lock = threading.Lock()
        self._macro_gen = 0
        self._macro_thread: Optional[threading.Thread] = None
        self._last_greet_ts = 0.0
        self._last_dim_ts = 0.0
        self._last_bat_ts = 0.0
        self._ws_thread: Optional[threading.Thread] = None
        if HAS_WEBSOCKETS:
            self._ws_thread = threading.Thread(target=self._run_ws, daemon=True, name="ws-bridge")
            self._ws_thread.start()

    def _run_ws(self):
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._serve())
        except Exception as e:
            if get_state("running"):
                log_event(f"WS Sunucu Hatası: {e}")
        finally:
            try:
                self.loop.close()
            except Exception:
                pass

    async def _send_all(self, msg: str):
        if not self.clients:
            return
        targets = list(self.clients)
        results = await asyncio.gather(*(c.send(msg) for c in targets), return_exceptions=True)
        for ws, res in zip(targets, results):
            if isinstance(res, Exception):
                self.clients.discard(ws)

    async def _serve(self):
        async with websockets.serve(self._handler, WS_HOST, WS_PORT, ping_interval=10, ping_timeout=10):
            last_ping = 0.0
            while get_state("running"):
                now = time.time()
                if self.clients and (now - last_ping) >= 15.0:
                    last_ping = now
                    await self._send_all(json.dumps({"type": "ping", "ts": now}))
                await asyncio.sleep(0.5)

    def _cancel_active_macro(self):
        with self._macro_lock:
            self._macro_gen += 1
            self._macro_cancel.set()

    def _handle_sensor_automation(self, data: Dict[str, float]):
        """Doğrulanmış ESP32 telemetri sensörlerine göre otomatik davranış."""
        now = time.time()
        try:
            if "light_lux" in data:
                lux = data["light_lux"]
                if lux < 25 and (now - self._last_dim_ts) > 1800:
                    self._last_dim_ts = now
                    set_state("eye_mood", "uyuyan")
                    set_state("eye_theme", "amber")
                    log_event("ESP32 ışık sensörü düşük ışık algıladı -> uyuyan/amber mod.")
            if "distance_cm" in data:
                dist = data["distance_cm"]
                if 5 <= dist <= 45 and (now - self._last_greet_ts) > 300:
                    self._last_greet_ts = now
                    set_state("eye_mood", "mutlu")
                    log_event(f"ESP32 yaklaşma algıladı ({dist:.0f} cm) -> gözler canlandı.")
            if "battery_pct" in data:
                bat = data["battery_pct"]
                if bat <= 18 and (now - self._last_bat_ts) > 900:
                    self._last_bat_ts = now
                    push_ui_alert(f"Robot gövde pili düşük: %{bat:.0f}")
        except Exception:
            pass

    async def _handler(self, ws, *args):
        if WS_AUTH_TOKEN:
            req_path = getattr(getattr(ws, "request", None), "path", None) or getattr(ws, "path", "") or ""
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(req_path).query)
            tok = (qs.get("token") or [""])[0].strip()
            if not secrets.compare_digest(tok, WS_AUTH_TOKEN):
                await ws.close(code=1008, reason="Unauthorized")
                return
        elif not WS_ALLOW_UNAUTH_LAN:
            rem = getattr(ws, "remote_address", None)
            rem_ip = str(rem[0]) if isinstance(rem, tuple) and rem else ""
            if rem_ip not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
                await ws.close(code=1008, reason="Token required for remote WebSocket")
                return
        self.clients.add(ws)
        set_state("esp32_connected", True)
        try:
            async for raw in ws:
                try:
                    data = json.loads(raw)
                    if not isinstance(data, dict):
                        continue
                    msg_type = data.get("type")
                    if msg_type == "pong":
                        ts_raw = data.get("ts")
                        if ts_raw is not None and not isinstance(ts_raw, bool):
                            rtt = int((time.time() - float(ts_raw)) * 1000)
                            if 0 <= rtt <= 60000:
                                set_state("esp32_ping_ms", max(1, rtt))
                    elif msg_type == "telemetry":
                        clean_tel = _validate_telemetry(data)
                        with telemetry_lock:
                            telemetry_data["body_connected"] = True
                            for tk_k, tk_v in clean_tel.items():
                                telemetry_data[tk_k] = tk_v
                        if clean_tel:
                            self._handle_sensor_automation(clean_tel)
                except Exception:
                    pass
        finally:
            self.clients.discard(ws)
            if not self.clients:
                set_state("esp32_connected", False)
                set_state("esp32_ping_ms", -1)

    def shutdown(self):
        self._cancel_active_macro()
        with self._macro_lock:
            mt = self._macro_thread
        if mt is not None and mt.is_alive() and threading.current_thread() is not mt:
            mt.join(timeout=1.0)
        with self.lock:
            if self._stop_timer:
                self._stop_timer.cancel()
                self._stop_timer = None
        if self._ws_thread is not None and self._ws_thread.is_alive():
            self._ws_thread.join(timeout=2.0)

    def _broadcast_json(self, payload: dict):
        if not self.loop.is_running():
            return
        msg = json.dumps(payload)
        try:
            asyncio.run_coroutine_threadsafe(self._send_all(msg), self.loop)
        except Exception:
            pass

    def move(self, direction: str, duration_sec: float = 2.5, speed: Optional[int] = None, _from_macro: bool = False) -> str:
        d = tr_lower((direction or "").strip())
        alias = {
            "gel": "forward", "ileri": "forward", "git": "backward", "geri": "backward",
            "sol": "left", "sag": "right", "sağ": "right", "dolas": "roam", "dur": "stop",
        }
        cmd = alias.get(d, d)
        if cmd not in VALID_MOVE_COMMANDS:
            return f"Geçersiz yön: {direction}"
        if _settings.body_lock_active and cmd != "stop":
            return "Gövde hareket kilidi AKTİF (/govde_kilit kapat ile serbest bırakabilirsin)."

        # Dışarıdan gelen stop veya manuel yön komutu, devam eden makroyu anında iptal eder
        if not _from_macro:
            self._cancel_active_macro()

        with self.lock:
            if self._stop_timer:
                self._stop_timer.cancel()
                self._stop_timer = None
            if speed is not None:
                set_state("robot_speed", max(30, min(100, int(speed))))
            sp = int(get_state("robot_speed") or 70)
            self.seq_id += 1
            self.last_dir = cmd
            self._broadcast_json({"seq": self.seq_id, "cmd": cmd, "speed": sp if cmd != "stop" else 0})
            set_state("last_move_cmd", cmd.upper())
            set_state("last_move_time", time.time())
            with state_lock:
                hist = app_state["move_history"]
                hist.append(f"{datetime.now(TR_TZ).strftime('%H:%M:%S')} -> {cmd.upper()} (%{sp})")
                if len(hist) > 10:
                    del hist[:-10]
            if cmd != "stop" and duration_sec > 0:
                self._stop_timer = threading.Timer(float(duration_sec), lambda: self.move("stop", 0))
                self._stop_timer.daemon = True
                self._stop_timer.start()
        return f"Gövde komutu '{cmd}' (Hız: %{sp}) işlendi."

    def run_sequence(self, steps: List[Tuple[str, float]], label: str = "Makro") -> str:
        if not steps:
            return "Çalıştırılacak makro adımı yok."
        with self._macro_lock:
            self._macro_gen += 1
            my_gen = self._macro_gen
            self._macro_cancel.clear()

        def _worker(gen: int):
            try:
                for act, dur in steps:
                    if not get_state("running"):
                        break
                    with self._macro_lock:
                        if gen != self._macro_gen or self._macro_cancel.is_set():
                            break
                    self.move(act, duration_sec=0, _from_macro=True)
                    wait_s = max(0.1, float(dur))
                    if self._macro_cancel.wait(timeout=wait_s):
                        break
            finally:
                with self._macro_lock:
                    is_current = (gen == self._macro_gen)
                if is_current:
                    self.move("stop", duration_sec=0, _from_macro=True)

        t = threading.Thread(target=_worker, args=(my_gen,), daemon=True, name=f"macro-g{my_gen}")
        with self._macro_lock:
            self._macro_thread = t
        t.start()
        return f"'{label}' hareket makrosuna başlandı ({len(steps)} adım)."


robot_bridge = RobotBodyBridge()


def save_macro_from_spec(name: str, spec: str) -> str:
    m_key = re.sub(r"[^a-z0-9_çğıöşü]+", "", tr_lower(name.strip())).strip("_")
    if not m_key:
        return "Geçerli bir makro adı girin."
    steps: List[Tuple[str, float]] = []
    alias = {"gel": "forward", "ileri": "forward", "git": "backward", "geri": "backward", "sol": "left", "sag": "right", "sağ": "right", "dolas": "roam"}
    for part in re.split(r"[;,]+", spec.strip()):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            act_raw, dur_raw = part.split(":", 1)
        else:
            toks = part.split()
            act_raw = toks[0]
            dur_raw = toks[1] if len(toks) > 1 else "1.0"
        act = alias.get(tr_lower(act_raw.strip()), tr_lower(act_raw.strip()))
        if act not in VALID_MOVE_COMMANDS or act == "stop":
            continue
        try:
            dur = max(0.2, min(8.0, float(dur_raw.strip())))
        except ValueError:
            dur = 1.0
        steps.append((act, dur))
    if not steps:
        return "Adım bulunamadı. Örnek: ileri:1.2,sag:0.5,ileri:1.2"
    with state_lock:
        app_state["saved_macros"][m_key] = steps
    save_settings_atomic()
    return f"'{m_key}' makrosu kaydedildi ({len(steps)} adım)."


def run_saved_macro(name: str) -> str:
    m_key = re.sub(r"[^a-z0-9_çğıöşü]+", "", tr_lower(name.strip())).strip("_")
    macros = get_state("saved_macros") or {}
    steps = macros.get(m_key)
    if not steps:
        avail = ", ".join(macros.keys()) if macros else "yok"
        return f"'{m_key}' makrosu bulunamadı. Kayıtlı makrolar: {avail}."
    return robot_bridge.run_sequence(steps, label=m_key)
