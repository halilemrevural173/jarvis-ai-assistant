# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Ayrı Süreçte (Subprocess) Çalışan OLED Gözler (Ses Çakışmasız + Konsol Penceresiz)."""

import os
import sys
import json
import time
import math
import socket
import random
import ctypes
import subprocess
from ctypes import wintypes
from datetime import datetime
from typing import Optional

from settings import (
    HAS_PYGAME, ENABLE_OLED, ENABLE_OLED_SUBPROCESS, OLED_UDP_PORT,
    EYE_THEMES, EYE_BLINK_SPEED, EYE_LOOK_SPEED, ASSISTANT_NAME, TR_TZ,
    get_state, set_state, log_event,
)


class OledController:
    def __init__(self):
        self._proc: Optional[subprocess.Popen] = None
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._stop = False

    def start(self):
        if not ENABLE_OLED or not HAS_PYGAME:
            return
        if ENABLE_OLED_SUBPROCESS:
            try:
                popen_kwargs = {
                    "stdout": subprocess.DEVNULL,
                    "stderr": subprocess.DEVNULL,
                }
                if os.name == "nt":
                    # Boş CMD penceresi açılmasını engelle
                    popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                if getattr(sys, "frozen", False):
                    worker_cmd = [sys.executable, "--oled-worker", str(OLED_UDP_PORT)]
                else:
                    worker_cmd = [sys.executable, os.path.abspath(__file__), "--worker", str(OLED_UDP_PORT)]
                self._proc = subprocess.Popen(worker_cmd, **popen_kwargs)
                import threading
                threading.Thread(target=self._push_loop, daemon=True, name="oled-udp").start()
                log_event("OLED gözler ayrı alt süreçte başlatıldı.")
                return
            except Exception as e:
                log_event(f"OLED alt süreç hatası ({e}), aynı süreçte başlatılacak.")
        import threading
        threading.Thread(target=run_oled_worker, args=(0, True), daemon=True, name="oled-inline").start()

    def _push_loop(self):
        while get_state("running") and not self._stop:
            enabled = get_state("oled_eyes_enabled")
            enabled = True if enabled is None else bool(enabled)
            if not enabled:
                if self._proc is not None:
                    try:
                        self._sock.sendto(json.dumps({"running": False}).encode("utf-8"), ("127.0.0.1", OLED_UDP_PORT))
                    except Exception:
                        pass
                    try:
                        self._proc.terminate()
                        self._proc.wait(timeout=2)
                    except Exception:
                        pass
                    self._proc = None
                time.sleep(0.4)
                continue
            elif self._proc is None and ENABLE_OLED and HAS_PYGAME and ENABLE_OLED_SUBPROCESS:
                try:
                    script = os.path.abspath(__file__)
                    pk = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
                    if os.name == "nt":
                        pk["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                    cmd = [sys.executable, "--oled-worker", str(OLED_UDP_PORT)] if getattr(sys, "frozen", False) else [sys.executable, script, "--worker", str(OLED_UDP_PORT)]
                    self._proc = subprocess.Popen(cmd, **pk)
                except Exception:
                    pass
            try:
                idle_sec = max(0.0, time.time() - float(get_state("last_user_activity_ts") or time.time()))
                payload = {
                    "running": bool(get_state("running")),
                    "theme": str(get_state("eye_theme") or "camgobegi"),
                    "shape": str(get_state("eye_shape") or "kare"),
                    "mood": str(get_state("eye_mood") or "normal"),
                    "weather": str(get_state("weather_effect") or "none"),
                    "speaking": bool(get_state("is_speaking")),
                    "live": bool(get_state("live_active")),
                    "audio_level": float(get_state("audio_level") or 0.0),
                    "pomo_progress": float(get_state("pomo_progress") or 0.0),
                    "gs_matchday": bool(get_state("gs_matchday")),
                    "topmost": bool(get_state("always_on_top")),
                    "model": str(get_state("active_model") or ""),
                    "idle_sec": idle_sec,
                }
                self._sock.sendto(json.dumps(payload).encode("utf-8"), ("127.0.0.1", OLED_UDP_PORT))
            except Exception:
                pass
            time.sleep(0.10)

    def stop(self):
        self._stop = True
        try:
            self._sock.sendto(json.dumps({"running": False}).encode("utf-8"), ("127.0.0.1", OLED_UDP_PORT))
        except Exception:
            pass
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=2)
            except Exception:
                pass
            self._proc = None
        try:
            self._sock.close()
        except Exception:
            pass


def _set_topmost(pygame_mod, topmost: bool):
    if os.name != "nt":
        return
    try:
        hwnd = pygame_mod.display.get_wm_info().get("window")
        if hwnd:
            ctypes.windll.user32.SetWindowPos(hwnd, -1 if topmost else -2, 0, 0, 0, 0, 0x0001 | 0x0002)
    except Exception:
        pass


def run_oled_worker(udp_port: int = OLED_UDP_PORT, inline_mode: bool = False):
    import pygame
    # Sadece display ve font başlat: pygame.mixer ses cihazını kilitlemesin!
    pygame.display.init()
    pygame.font.init()

    sock = None
    if not inline_mode and udp_port > 0:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", udp_port))
            sock.setblocking(False)
        except OSError as e:
            log_event(f"[OLED] UDP port {udp_port} bağlanamadı: {e}")
            pygame.display.quit()
            return

    st = {
        "running": True, "theme": "camgobegi", "shape": "kare", "mood": "normal",
        "weather": "none", "speaking": False, "live": False, "audio_level": 0.0,
        "pomo_progress": 0.0, "gs_matchday": False, "topmost": True, "model": "", "idle_sec": 0.0,
    }

    def make_win(mini: bool):
        sc = 2 if mini else 4
        w, h = 128 * sc, 64 * sc
        scr = pygame.display.set_mode((w, h), pygame.NOFRAME if mini else 0)
        pygame.display.set_caption(f"{ASSISTANT_NAME} OLED (M: Mini | Space: Sustur)")
        _set_topmost(pygame, st["topmost"] or mini)
        return scr, sc, w, h

    scr_cx, scr_cy = 960.0, 540.0
    if os.name == "nt":
        try:
            scr_cx = ctypes.windll.user32.GetSystemMetrics(0) / 2.0
            scr_cy = ctypes.windll.user32.GetSystemMetrics(1) / 2.0
        except Exception:
            pass

    cur_mini = False
    screen, scale, w, h = make_win(cur_mini)
    font = pygame.font.SysFont("consolas", max(11, 4 * scale))
    clock = pygame.time.Clock()
    next_blink = time.time() + 3.0
    blink_until = 0.0
    look_x, look_y = 0.0, 0.0
    last_topmost = True
    drops = [{"x": random.randint(0, w), "y": random.randint(0, h), "s": random.uniform(2, 5)} for _ in range(18)]

    while st["running"]:
        now = time.time()
        if inline_mode:
            st["running"] = bool(get_state("running"))
            st["theme"] = str(get_state("eye_theme") or "camgobegi")
            st["shape"] = str(get_state("eye_shape") or "kare")
            st["mood"] = str(get_state("eye_mood") or "normal")
            st["weather"] = str(get_state("weather_effect") or "none")
            st["speaking"] = bool(get_state("is_speaking"))
            st["live"] = bool(get_state("live_active"))
            st["audio_level"] = float(get_state("audio_level") or 0.0)
            st["pomo_progress"] = float(get_state("pomo_progress") or 0.0)
            st["gs_matchday"] = bool(get_state("gs_matchday"))
            st["topmost"] = bool(get_state("always_on_top"))
            st["model"] = str(get_state("active_model") or "")
            st["idle_sec"] = max(0.0, now - float(get_state("last_user_activity_ts") or now))
        elif sock is not None:
            while True:
                try:
                    raw, _ = sock.recvfrom(4096)
                    st.update(json.loads(raw.decode("utf-8")))
                except BlockingIOError:
                    break
                except Exception:
                    break

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                st["running"] = False
                if inline_mode:
                    set_state("running", False)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_m:
                    cur_mini = not cur_mini
                    screen, scale, w, h = make_win(cur_mini)
                elif ev.key == pygame.K_SPACE and inline_mode:
                    set_state("interrupt_speech", True)
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
                cur_mini = not cur_mini
                screen, scale, w, h = make_win(cur_mini)

        want_top = bool(st["topmost"]) or cur_mini
        if want_top != last_topmost:
            last_topmost = want_top
            _set_topmost(pygame, want_top)

        if now >= next_blink:
            blink_until = now + 0.14
            next_blink = now + random.uniform(2.5, 5.5) / max(0.4, EYE_BLINK_SPEED)

        is_sleepy = st["mood"] == "uyuyan" or st["idle_sec"] > 600
        yawn_active = is_sleepy and (int(now) % 18 == 0)

        if os.name == "nt":
            pt = wintypes.POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            tx = max(-6 * scale, min(6 * scale, (pt.x - scr_cx) / 140.0 * scale))
            ty = max(-4 * scale, min(4 * scale, (pt.y - scr_cy) / 140.0 * scale))
        else:
            tx, ty = 0.0, 0.0
        if st["mood"] == "dusunen":
            tx, ty = math.sin(now * 3.8) * 5 * scale, -1.5 * scale
        spd = max(0.05, min(0.60, EYE_LOOK_SPEED))
        look_x += (tx - look_x) * spd
        look_y += (ty - look_y) * spd

        bg = (8, 12, 18)
        color = (255, 70, 70) if st["mood"] == "uyarili" else EYE_THEMES.get(st["theme"], (0, 235, 255))
        if st["gs_matchday"] and int(now * 2) % 2 == 0:
            color = (220, 38, 38)
        screen.fill(bg)

        wef = st["weather"]
        if wef == "storm" and random.random() < 0.03:
            screen.fill((55, 65, 95))
            pygame.draw.line(screen, (255, 250, 180), (w - 40, 0), (w - 55, 28), 3)
            pygame.draw.line(screen, (255, 250, 180), (w - 55, 28), (w - 35, 56), 2)
        if wef in ("rain", "snow", "storm"):
            for d in drops:
                d["y"] = (d["y"] + d["s"] * (2.2 if wef in ("rain", "storm") else 0.7)) % h
                if wef in ("rain", "storm"):
                    pygame.draw.line(screen, (70, 150, 230), (int(d["x"]), int(d["y"])), (int(d["x"]) - 2, int(d["y"]) + 6), 1)
                else:
                    pygame.draw.circle(screen, (215, 235, 255), (int(d["x"]), int(d["y"])), 2)
        elif wef == "sun":
            sx, sy = w - 18 * scale // 2, 10 * scale // 2 + 6
            pygame.draw.circle(screen, (255, 210, 75), (sx, sy), 4 * scale // 2 + 2)
            for k in range(8):
                ang = now * 0.8 + k * (math.pi / 4)
                pygame.draw.line(screen, (255, 210, 75), (sx + math.cos(ang) * 10, sy + math.sin(ang) * 10), (sx + math.cos(ang) * 16, sy + math.sin(ang) * 16), 2)

        lx, rx = int(36 * scale + look_x), int(92 * scale + look_x)
        cy = int(26 * scale + look_y)
        ew, eh = 24 * scale, 22 * scale
        shape = st["shape"]

        if now < blink_until or is_sleepy:
            bar_h = 6 if yawn_active else 4
            pygame.draw.rect(screen, color, (lx - ew // 2, cy - bar_h // 2, ew, bar_h))
            pygame.draw.rect(screen, color, (rx - ew // 2, cy - bar_h // 2, ew, bar_h))
            if yawn_active:
                pygame.draw.ellipse(screen, color, (w // 2 - 10, int(46 * scale), 20, 14), 2)
        elif shape == "yuvarlak":
            pygame.draw.circle(screen, color, (lx, cy), ew // 2)
            pygame.draw.circle(screen, color, (rx, cy), ew // 2)
        elif shape == "kedi":
            pygame.draw.ellipse(screen, color, (lx - ew // 2, cy - eh // 2, ew, eh))
            pygame.draw.ellipse(screen, color, (rx - ew // 2, cy - eh // 2, ew, eh))
            pygame.draw.ellipse(screen, bg, (lx - 2 * scale, cy - eh // 2 + 3 * scale, 4 * scale, eh - 6 * scale))
            pygame.draw.ellipse(screen, bg, (rx - 2 * scale, cy - eh // 2 + 3 * scale, 4 * scale, eh - 6 * scale))
        elif shape == "anime":
            pygame.draw.ellipse(screen, color, (lx - ew // 2, cy - eh // 2 - 2 * scale, ew, eh + 4 * scale))
            pygame.draw.ellipse(screen, color, (rx - ew // 2, cy - eh // 2 - 2 * scale, ew, eh + 4 * scale))
            pygame.draw.circle(screen, (245, 252, 255), (lx - 4 * scale, cy - 5 * scale), 4 * scale)
            pygame.draw.circle(screen, (245, 252, 255), (rx - 4 * scale, cy - 5 * scale), 4 * scale)
        else:
            pygame.draw.rect(screen, color, (lx - ew // 2, cy - eh // 2, ew, eh), border_radius=10 if shape == "kare" else 0)
            pygame.draw.rect(screen, color, (rx - ew // 2, cy - eh // 2, ew, eh), border_radius=10 if shape == "kare" else 0)

        if st["mood"] == "mutlu":
            pygame.draw.polygon(screen, bg, [(lx - ew // 2, cy + eh // 2 + 1), (lx + ew // 2, cy + eh // 2 + 1), (lx, cy + 2)])
            pygame.draw.polygon(screen, bg, [(rx - ew // 2, cy + eh // 2 + 1), (rx + ew // 2, cy + eh // 2 + 1), (rx, cy + 2)])

        if st["speaking"] or st["live"]:
            lvl = st["audio_level"] if st["live"] else 0.6
            for i in range(-4, 5):
                bh = int((abs(math.sin(now * 14 + i)) * lvl + 0.14) * 10 * scale)
                pygame.draw.rect(screen, color, (w // 2 + i * 6 * scale, 48 * scale - bh // 2, 4 * scale, bh), border_radius=2)

        pp = float(st["pomo_progress"] or 0.0)
        if pp > 0.0:
            bar_w = int(w * max(0.02, min(1.0, pp)))
            pygame.draw.rect(screen, (30, 41, 59), (0, h - 5, w, 5))
            pygame.draw.rect(screen, (34, 197, 94), (0, h - 5, bar_w, 5))

        act_m = st["model"]
        st_txt = f"{datetime.now(TR_TZ).strftime('%H:%M')} | {act_m.split('-')[1] if '-' in act_m else act_m}"
        lbl = font.render(st_txt, True, (148, 163, 184))
        screen.blit(lbl, (8, h - lbl.get_height() - 8))
        pygame.display.flip()
        clock.tick(30)

    if sock is not None:
        sock.close()
    pygame.display.quit()


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--worker":
        port = int(sys.argv[2]) if len(sys.argv) >= 3 else OLED_UDP_PORT
        run_oled_worker(port, inline_mode=False)
