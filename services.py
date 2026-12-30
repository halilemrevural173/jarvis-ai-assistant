# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Zamanlayıcı (Kilitlenmesiz Pomodoro), SSRF Redirect Koruması, Spor/F1 Alarmları, Sahneler, Self-Test & MCP Araç Köprüsü."""

import os
import io
import re
import csv
import glob
import html
import json
import time
import math
import shutil
import difflib
import sqlite3
import ctypes
import threading
import subprocess
import webbrowser
import urllib.parse
import urllib.request
from ctypes import wintypes
from datetime import datetime, timedelta
from typing import List, Optional, Tuple, Dict, Any

from google import genai
from google.genai import types

import settings
from settings import (
    BASE_DIR, HAS_PIL, HAS_PYPDF, HAS_PYGAME, HAS_PYAUDIO,
    BACKUP_DIR, NOTES_DIR, SCREENSHOTS_DIR, EXPORTS_DIR, QUICK_NOTES_FILE, GS_CACHE_FILE,
    DB_FILE, TR_TZ, DEFAULT_CITY, YKS_TARGET_DATE, APP_GROUPS, SCENES,
    ENABLE_PC_CONTROL, ENABLE_AUTO_SPORTS_ALERTS, ENABLE_DOWNLOADS_WATCHER, ENABLE_WINDOW_MONITOR,
    EYE_THEMES, EYE_SHAPES, EYE_MOODS, REPLY_STYLES, LANG_LOCKS,
    _WINDOWS_PROTECTED_PROCS, reminder_wakeup_event,
    NEURO_MODEL, get_state, set_state, log_event, tr_lower, save_settings_atomic,
    push_ui_alert, safe_eval_math, parse_reminder_time, read_os_clipboard,
    check_network_quick, win_creation_flags,
)
from security import is_safe_public_url, dpapi_protect_text, dpapi_unprotect_text
from ai_router import ai_router, neuro_executor
from audio import speak, play_earcon, apply_voice_profile, set_voice_by_name, set_ambient_sound, set_binaural_beats
from body_bridge import robot_bridge, save_macro_from_spec, run_saved_macro
from rag import format_rag_results
from news_module import format_news_report
from plugins_mgr import get_plugin_tools, get_mcp_tools, call_mcp_tool

if HAS_PIL:
    from PIL import ImageGrab, Image
if HAS_PYPDF:
    from pypdf import PdfReader, PdfWriter


# =========================================================
# 1. PC & DOSYA YARDIMCILARI
# =========================================================
def safe_kill_process(name: str) -> str:
    clean = (name or "").strip()
    if not clean:
        return "Süreç adı boş."
    proc = clean if clean.lower().endswith(".exe") else f"{clean}.exe"
    if proc.lower() in _WINDOWS_PROTECTED_PROCS:
        return f"Kritik sistem süreci ({proc}) güvenlik nedeniyle kapatılamaz."
    try:
        subprocess.run(
            ["taskkill", "/IM", proc, "/F"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
            creationflags=win_creation_flags(),
        )
        return f"{proc} kapatıldı."
    except subprocess.TimeoutExpired:
        return f"{proc} kapatma zaman aşımına uğradı."
    except Exception as e:
        return f"{proc} kapatılamadı: {e}"


def launch_app_item(name: str):
    apps = {
        "spotify": "spotify:", "chrome": "chrome", "discord": "discord:",
        "code": "code", "hesap": "calc.exe", "steam": "steam://open/main",
    }
    os.startfile(apps.get(tr_lower(name.strip()), name.strip()))


def activate_background_audio(target: str = "") -> str:
    t = (target or "").strip()
    if ENABLE_PC_CONTROL and os.name == "nt":
        if t.startswith(("http://", "https://")):
            webbrowser.open(t)
        elif t:
            try:
                launch_app_item(t)
            except Exception:
                webbrowser.open("https://www.youtube.com/watch?v=jfKfPfyJRdk")
        else:
            ctypes.windll.user32.keybd_event(0xB3, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0xB3, 0, 2, 0)
            for _ in range(4):
                ctypes.windll.user32.keybd_event(0xAE, 0, 0, 0)
                ctypes.windll.user32.keybd_event(0xAE, 0, 2, 0)
    return f"Arka plan sesi ayarlandı ({t or 'mevcut oynatıcı'})."


def send_media_key(action: str) -> str:
    if not (ENABLE_PC_CONTROL and os.name == "nt"):
        return "Medya kontrolü yalnızca Windows'ta desteklenir."
    vks = {"play_pause": 0xB3, "next": 0xB0, "prev": 0xB1, "vol_up": 0xAF, "vol_down": 0xAE, "mute": 0xAD}
    act = tr_lower((action or "play_pause").strip())
    vk = vks.get(act, 0xB3)
    for _ in range(3 if "vol" in act else 1):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return f"Medya komutu uygulandı: {act}"


def get_spotify_track() -> str:
    if os.name != "nt":
        return "Yalnızca Windows'ta desteklenir."
    try:
        ps = "$p = Get-Process Spotify -ErrorAction SilentlyContinue | Where-Object {$_.MainWindowTitle -ne '' } | Select-Object -First 1; if ($p) { Write-Output $p.MainWindowTitle }"
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps],
            text=True, encoding="utf-8", errors="replace", timeout=5,
            creationflags=win_creation_flags(),
        ).strip()
        return out if out and out.lower() not in ("spotify", "spotify free", "spotify premium") else "Spotify'da çalan parça algılanmadı."
    except Exception as e:
        return f"Spotify bilgisi alınamadı: {e}"


def set_brightness_win(level: int) -> str:
    lvl = max(10, min(100, int(level)))
    if ENABLE_PC_CONTROL and os.name == "nt":
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, {lvl})"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=6,
                creationflags=win_creation_flags(),
            )
        except Exception as e:
            return f"Parlaklık ayarlanamadı: {e}"
    return f"Parlaklık %{lvl} yapıldı."


def crop_screen_region(img, region: str):
    w_px, h_px = img.size
    r = tr_lower((region or "").strip())
    if r == "orta":
        return img.crop((w_px // 5, h_px // 5, 4 * w_px // 5, 4 * h_px // 5))
    if r == "sol":
        return img.crop((0, 0, w_px // 2, h_px))
    if r == "sag":
        return img.crop((w_px // 2, 0, w_px, h_px))
    if r == "ust":
        return img.crop((0, 0, w_px, h_px // 2))
    if r == "alt":
        return img.crop((0, h_px // 2, w_px, h_px))
    return img


def append_quick_note_line(text: str) -> str:
    clean = (text or "").strip()
    if not clean:
        return "Kaydedilecek metin boş."
    with open(QUICK_NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(f"- [{datetime.now(TR_TZ).strftime('%d.%m %H:%M')}] {clean}\n")
    return "Metin hızlı not defterine (notlarim.md) aktarıldı."


def backup_quick_notes_file() -> str:
    if not os.path.exists(QUICK_NOTES_FILE):
        return "Yedeklenecek not dosyası bulunamadı."
    dst = os.path.join(BACKUP_DIR, f"notlarim_{datetime.now(TR_TZ).strftime('%Y%m%d_%H%M%S')}.md")
    shutil.copy2(QUICK_NOTES_FILE, dst)
    return f"Hızlı notlar yedeklendi: {dst}"


def pc_touchpad_action(dx: int = 0, dy: int = 0, click: str = ""):
    if os.name != "nt" or not ENABLE_PC_CONTROL:
        return
    u32 = ctypes.windll.user32
    if dx or dy:
        pt = wintypes.POINT()
        u32.GetCursorPos(ctypes.byref(pt))
        u32.SetCursorPos(int(pt.x + dx), int(pt.y + dy))
    if click == "left":
        u32.mouse_event(0x0002, 0, 0, 0, 0)
        u32.mouse_event(0x0004, 0, 0, 0, 0)
    elif click == "right":
        u32.mouse_event(0x0008, 0, 0, 0, 0)
        u32.mouse_event(0x0010, 0, 0, 0, 0)


def pc_presentation_key(action: str) -> str:
    if os.name != "nt" or not ENABLE_PC_CONTROL:
        return "Yalnızca Windows'ta desteklenir."
    vk = {"next": 0x27, "prev": 0x25, "start": 0x74, "esc": 0x1B}.get(action, 0x27)
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return f"Sunum tuşu gönderildi: {action}"


def list_open_windows_win() -> List[str]:
    if os.name != "nt":
        return []
    try:
        ps = "Get-Process | Where-Object {$_.MainWindowTitle -ne ''} | Select-Object -ExpandProperty ProcessName -Unique"
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps],
            text=True, encoding="utf-8", errors="replace", timeout=5,
            creationflags=win_creation_flags(),
        )
        return [x.strip() for x in out.splitlines() if x.strip()][:20]
    except Exception:
        return []


def fetch_pc_system_stats() -> str:
    tot, _, free = shutil.disk_usage(BASE_DIR)
    disk_s = f"Boş Disk: {free / (1024 ** 3):.1f}/{tot / (1024 ** 3):.1f} GB"
    up_s = ""
    if os.name == "nt":
        try:
            mins = int(ctypes.windll.kernel32.GetTickCount64() // 60000)
            up_s = f" | Uptime: {mins // 60}sa {mins % 60}dk"
        except Exception:
            pass
    return f"Model: {get_state('active_model')} ({get_state('last_latency_sec')}s) | {disk_s}{up_s}"


def preview_organize_downloads() -> Tuple[List[Tuple[str, str]], str]:
    dl_dir = os.path.join(os.path.expanduser("~"), "Downloads")
    if not os.path.isdir(dl_dir):
        return [], "İndirilenler klasörü bulunamadı."
    cats = {
        "Gorseller": {".png", ".jpg", ".jpeg", ".webp", ".gif"},
        "Belgeler": {".pdf", ".doc", ".docx", ".txt", ".md", ".xlsx", ".csv", ".pptx"},
        "Arsivler": {".zip", ".rar", ".7z", ".tar", ".gz"},
        "Videolar": {".mp4", ".mkv", ".avi", ".mov"},
        "Kurulumlar": {".exe", ".msi"},
    }
    plan: List[Tuple[str, str]] = []
    for fn in os.listdir(dl_dir):
        fp = os.path.join(dl_dir, fn)
        if not os.path.isfile(fp):
            continue
        ext = os.path.splitext(fn)[1].lower()
        for folder, exts in cats.items():
            if ext in exts:
                plan.append((fp, os.path.join(dl_dir, folder, fn)))
                break
    if not plan:
        return [], "İndirilenler zaten düzenli (taşınacak dosya yok)."
    preview = "\n".join(f"- {os.path.basename(s)} -> {os.path.basename(os.path.dirname(d))}/" for s, d in plan[:15])
    more = f"\n... ve {len(plan) - 15} dosya daha" if len(plan) > 15 else ""
    return plan, f"Taşınacak {len(plan)} dosya (Dry-Run Önizleme):\n{preview}{more}"


def execute_organize_downloads(plan: List[Tuple[str, str]]) -> str:
    moved = 0
    for src, dst in plan:
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.exists(src):
                shutil.move(src, dst)
                moved += 1
        except Exception:
            pass
    return f"İndirilenler düzenlendi: {moved} dosya kategorilere taşındı."


def check_internet_speed() -> str:
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request("https://www.google.com/generate_204", headers={"User-Agent": "Mozilla/5.0"}), timeout=6) as r:
            ping_ms = int((time.time() - t0) * 1000)
            r.read()
    except Exception as e:
        return f"İnternet testi başarısız: {e}"
    try:
        t1 = time.time()
        with urllib.request.urlopen(urllib.request.Request("https://speed.cloudflare.com/__down?bytes=1000000", headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r2:
            data = r2.read()
            mbps = (len(data) * 8) / (max(0.05, time.time() - t1) * 1_000_000)
        return f"Ping: {ping_ms} ms | Yaklaşık İndirme Hızı: {mbps:.1f} Mbps."
    except Exception:
        return f"Ping: {ping_ms} ms | Bağlantı aktif."


def analyze_local_file(file_path: str, instruction: str = "") -> str:
    fp = (file_path or "").strip().strip('"')
    if not fp or not os.path.exists(fp):
        return "Dosya bulunamadı."
    ext = os.path.splitext(fp)[1].lower()
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        with open(fp, "rb") as f:
            raw = f.read()
        mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
        prompt = instruction.strip() or "Bu görseldeki içeriği veya soruyu açık ve net şekilde çöz/açıkla."
        res = ai_router.generate_raw([types.Part.from_bytes(data=raw, mime_type=mime), prompt], timeout=22)
        return (getattr(res, "text", None) or "Görsel analiz edilemedi.").strip()
    if ext == ".pdf" and HAS_PYPDF:
        txt = "\n".join((p.extract_text() or "") for p in PdfReader(fp).pages[:15])
    else:
        with open(fp, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
    snippet = txt[:9000]
    if not snippet.strip():
        return "Dosya içeriği boş veya okunamadı."
    ask = instruction.strip() or (
        "Bu Python/kod dosyasındaki varsa hataları bul ve kısa özet çıkar:"
        if ext == ".py" else "Bu belgenin temel noktalarını kısa ve anlaşılır maddeler halinde özetle:"
    )
    return ai_router.generate(f"{ask}\n\nDosya ({os.path.basename(fp)}):\n{snippet}", timeout=22)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Yönlendirmelerde (301/302/307/308) SSRF kontrolünü yeniden uygular."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        ok, err = is_safe_public_url(newurl)
        if not ok:
            raise urllib.error.URLError(f"Güvensiz yönlendirme engellendi: {err}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def summarize_web_url(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return "Özetlenecek URL gerekli."
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    ok_url, err_msg = is_safe_public_url(u)
    if not ok_url:
        return err_msg
    try:
        opener = urllib.request.build_opener(_SafeRedirectHandler())
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with opener.open(req, timeout=10) as r:
            raw_html = r.read().decode("utf-8", errors="replace")
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", raw_html, flags=re.S | re.I)
        text_only = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cleaned)).strip()[:8000]
        if len(text_only) < 80:
            return "Sayfadan yeterli metin çekilemedi."
        return ai_router.generate(f"Şu web sayfasının içeriğini 4-5 kısa maddede Türkçe özetle:\n{text_only}", timeout=18)
    except Exception as e:
        return f"Sayfa okunamadı: {e}"


def run_system_diagnostics() -> str:
    net_ok = "Var" if check_network_quick(timeout=2.0) else "Yok"
    mods = f"Pygame:{'OK' if HAS_PYGAME else 'Yok'} | PyAudio:{'OK' if HAS_PYAUDIO else 'Yok'} | PIL:{'OK' if HAS_PIL else 'Yok'} | PDF:{'OK' if HAS_PYPDF else 'Yok'}"
    return f"İnternet: {net_ok} | {ai_router.diagnostics()} | Modüller: {mods}"


def activate_night_mode() -> str:
    apply_voice_profile("gece")
    set_state("eye_theme", "amber")
    save_settings_atomic()
    set_brightness_win(25)
    return "Gece modu aktif: Ses profili 'gece', göz teması 'amber' ve ekran parlaklığı %25 yapıldı."


def restore_latest_backup(target: str = "db", memory=None) -> str:
    t = tr_lower((target or "db").strip())
    if t in ("not", "notlar"):
        files = sorted(glob.glob(os.path.join(BACKUP_DIR, "notlarim_*.md")))
        if not files:
            return "Geri yüklenecek not yedeği bulunamadı."
        shutil.copy2(files[-1], QUICK_NOTES_FILE)
        return f"Son not yedeği geri yüklendi: {os.path.basename(files[-1])}"
    files = sorted(glob.glob(os.path.join(BACKUP_DIR, "memory_*.db")))
    if not files:
        return "Geri yüklenecek veritabanı yedeği bulunamadı."
    safety_copy = os.path.join(BACKUP_DIR, f"before_restore_{int(time.time())}.db")
    try:
        if os.path.exists(DB_FILE):
            c_cur = None
            c_safe = None
            try:
                c_cur = sqlite3.connect(DB_FILE, timeout=5.0)
                c_safe = sqlite3.connect(safety_copy)
                c_cur.backup(c_safe, pages=64)
                c_safe.commit()
            finally:
                if c_safe is not None:
                    c_safe.close()
                if c_cur is not None:
                    c_cur.close()
        if memory is not None:
            memory.reopen_from_backup(files[-1])
        return f"Veritabanı yedeği güvenli şekilde geri yüklendi ({os.path.basename(files[-1])})."
    except Exception as e:
        return f"Veritabanı geri yükleme hatası: {e}"


def run_sourced_web_search(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return "Arama sorgusu boş olamaz."
    prompt = (
        f"Şu konuda güncel ve doğru bilgi ver, kullandığın web kaynaklarının başlıklarını ve URL'lerini "
        f"yanıtın sonunda 'Kaynaklar:' başlığı altında listele:\n{q}"
    )
    res = ai_router.generate_raw(prompt, config=types.GenerateContentConfig(tools=[{"google_search": {}}]))
    out = (getattr(res, "text", None) or "").strip()
    cands = getattr(res, "candidates", None) or []
    gm = getattr(cands[0], "grounding_metadata", None) if cands else None
    chunks = getattr(gm, "grounding_chunks", None) or []
    urls = []
    for ch in chunks:
        web = getattr(ch, "web", None)
        uri = getattr(web, "uri", None) if web else None
        title = getattr(web, "title", None) if web else ""
        if uri and uri not in urls:
            urls.append(uri)
            if uri not in out:
                out += f"\n- {title or 'Kaynak'}: {uri}"
    return out or "Kaynaklı arama sonucu bulunamadı."


# =========================================================
# 2. FİŞ->HARCAMA & SESLİ NOT->OTOMATİK AYRIŞTIRMA
# =========================================================
def parse_receipt_json(img_bytes: bytes, mime: str = "image/jpeg") -> Dict[str, Any]:
    prompt = (
        "Bu fiş/faturadaki toplam tutarı (sayı), en uygun tek kelimelik Türkçe kategoriyi "
        "(market, yemek, ulaşım, fatura, giyim, sağlık, teknoloji, diğer), tarih ve kısa açıklamayı "
        'sadece JSON olarak döndür: {"amount":0.0,"category":"diğer","date":"","summary":""}'
    )
    res = ai_router.generate_raw([types.Part.from_bytes(data=img_bytes, mime_type=mime), prompt], timeout=22)
    raw = (getattr(res, "text", None) or "").strip()
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if not m:
        return {"amount": 0.0, "category": "diğer", "date": "", "summary": raw[:180]}
    try:
        obj = json.loads(m.group(0))
        return {
            "amount": float(obj.get("amount") or 0.0),
            "category": str(obj.get("category") or "diğer")[:24],
            "date": str(obj.get("date") or "")[:20],
            "summary": str(obj.get("summary") or "")[:180],
        }
    except Exception:
        return {"amount": 0.0, "category": "diğer", "date": "", "summary": raw[:180]}


def parse_voice_note_and_route(audio_bytes: bytes, mime: str, memory) -> str:
    """Telefondan gelen kısa sesli notu yazıya döker ve görev/harcama/hatırlatıcı/not olarak kaydeder."""
    prompt = (
        "Bu ses kaydını Türkçe yazıya dök ve içindeki eylemleri sınıflandır. "
        "Sadece JSON döndür:\n"
        '{"transcript":"","tasks":[],"expenses":[{"amount":0,"category":"","note":""}],"reminders":[{"time":"","message":""}],"notes":[]}'
    )
    res = ai_router.generate_raw([types.Part.from_bytes(data=audio_bytes, mime_type=mime), prompt], timeout=30)
    raw = (getattr(res, "text", None) or "").strip()
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if not m:
        return f"Sesli not çözümlendi: {raw}"
    try:
        obj = json.loads(m.group(0))
    except Exception:
        return f"Sesli not çözümlendi: {raw}"
    actions = []
    for t in (obj.get("tasks") or []):
        if str(t).strip():
            memory.add_task(str(t).strip())
            actions.append(f"Görev: {t}")
    for ex in (obj.get("expenses") or []):
        if isinstance(ex, dict) and float(ex.get("amount") or 0) > 0:
            actions.append(memory.add_expense(float(ex["amount"]), str(ex.get("category") or "genel"), str(ex.get("note") or "")))
    for rm in (obj.get("reminders") or []):
        if isinstance(rm, dict) and str(rm.get("message") or "").strip():
            ts = parse_reminder_time(str(rm.get("time") or "")) or (time.time() + 600)
            rid = memory.add_reminder(str(rm["message"]).strip(), ts, "none")
            actions.append(f"Hatırlatıcı #{rid}: {rm['message']}")
    for nt in (obj.get("notes") or []):
        if str(nt).strip():
            append_quick_note_line(str(nt).strip())
            actions.append(f"Not: {nt}")
    tr_txt = str(obj.get("transcript") or "").strip()
    if not actions and tr_txt:
        append_quick_note_line(tr_txt)
        actions.append("Genel not olarak kaydedildi.")
    return f'Sesli Not: "{tr_txt}"\n' + "\n".join(f"- {a}" for a in actions)


# =========================================================
# 3. DOSYA İSVİÇRE ÇAKISI
# =========================================================
class FileSwissArmyKnife:
    @staticmethod
    def convert_file(src_path: str, target_ext: str) -> str:
        p = os.path.abspath((src_path or "").strip().strip('"'))
        if not os.path.exists(p):
            return f"Dosya bulunamadı: {src_path}"
        ext = tr_lower((target_ext or "").strip().lstrip("."))
        stem = os.path.splitext(p)[0]
        out_p = f"{stem}_donusturuldu.{ext}"
        try:
            if ext in ("webp", "png", "jpg", "jpeg", "pdf") and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")) and HAS_PIL:
                im = Image.open(p)
                if ext in ("jpg", "jpeg", "pdf"):
                    im = im.convert("RGB")
                im.save(out_p)
                return f"Görsel dönüştürüldü: {out_p}"
            if p.lower().endswith(".json") and ext == "csv":
                with open(p, "r", encoding="utf-8") as jf:
                    data = json.load(jf)
                if isinstance(data, list) and data and isinstance(data[0], dict):
                    with open(out_p, "w", encoding="utf-8", newline="") as cf:
                        w = csv.DictWriter(cf, fieldnames=list(data[0].keys()))
                        w.writeheader()
                        w.writerows(data)
                    return f"JSON -> CSV dönüştürüldü: {out_p}"
            if p.lower().endswith(".md") and ext == "html":
                with open(p, "r", encoding="utf-8") as mf:
                    body = html.escape(mf.read()).replace("\n", "<br>\n")
                with open(out_p, "w", encoding="utf-8") as hf:
                    hf.write(f"<!doctype html><html><meta charset='utf-8'><body>{body}</body></html>")
                return f"Markdown -> HTML dönüştürüldü: {out_p}"
            return "Desteklenen dönüşümler: Görsel (PNG/JPG/WEBP/PDF), JSON->CSV, MD->HTML."
        except Exception as e:
            return f"Dönüştürme hatası: {e}"

    @staticmethod
    def pdf_tool(action: str, files_csv: str, page_range: str = "") -> str:
        if not HAS_PYPDF:
            return "pypdf kurulu değil (pip install pypdf)."
        act = tr_lower((action or "").strip())
        files = [f.strip().strip('"') for f in (files_csv or "").split(",") if f.strip()]
        if not files:
            return "En az bir PDF dosya yolu vermelisin."
        try:
            writer = PdfWriter()
            if act in ("merge", "birlestir", "birleştir"):
                for fp in files:
                    for pg in PdfReader(fp).pages:
                        writer.add_page(pg)
                out = os.path.join(EXPORTS_DIR, f"birlesik_{int(time.time())}.pdf")
                with open(out, "wb") as f:
                    writer.write(f)
                return f"PDF'ler birleştirildi: {out}"
            if act in ("split", "bol", "böl"):
                r = PdfReader(files[0])
                total_pages = len(r.pages)
                if total_pages == 0:
                    return "PDF dosyası boş."
                m = re.match(r"(\d+)\s*-\s*(\d+)", (page_range or "").strip())
                s_idx = max(0, int(m.group(1)) - 1) if m else 0
                e_idx = min(total_pages, int(m.group(2))) if m else total_pages
                if s_idx >= e_idx:
                    return f"Geçersiz sayfa aralığı ({page_range}). Dosya toplam {total_pages} sayfa (ör. 1-{total_pages})."
                for i in range(s_idx, e_idx):
                    writer.add_page(r.pages[i])
                out = os.path.join(EXPORTS_DIR, f"ayrilmis_{s_idx + 1}_{e_idx}.pdf")
                with open(out, "wb") as f:
                    writer.write(f)
                return f"Sayfalar ayrıldı: {out}"
            return "Geçersiz PDF işlemi ('merge' veya 'split')."
        except Exception as e:
            return f"PDF işlem hatası: {e}"

    @staticmethod
    def diff_texts(text1: str, text2: str) -> str:
        d = list(difflib.unified_diff((text1 or "").splitlines(), (text2 or "").splitlines(), lineterm="", n=1))
        return ("Metin Farkları:\n" + "\n".join(d[:30])) if d else "İki metin birebir aynı, fark bulunamadı."


# =========================================================
# 4. ZAMANLAYICI, SPOR/F1 ALARMLARI & PROAKTİF RAPORLAR
# =========================================================
class TimerAndSportsSuite:
    def __init__(self, memory):
        self.memory = memory
        self.lock = threading.RLock()
        self.pomo_timer: Optional[threading.Timer] = None
        self.pomo_end = 0.0
        self.pomo_start = 0.0
        self.pomo_subject = "Genel"
        self.pomo_minutes = 25
        self._pomo_gen = 0
        self.exam_timer: Optional[threading.Timer] = None
        self.exam_end = 0.0
        self.exam_label = ""
        self._exam_gen = 0
        self.sw_start = 0.0
        self.sw_laps: List[float] = []
        self.gs_cache = ""
        self.gs_updated = 0.0
        self.gs_events: List[Dict[str, Any]] = []
        self.f1_next_dt: Optional[datetime] = None
        self.f1_next_name = ""
        self._alerted_events = set()
        self._last_bat_alert = 0.0
        self._last_morning_day = ""
        self._last_weekly_day = ""
        self._last_reflect_day = ""
        self._load_gs_cache()
        threading.Thread(target=self._reminder_loop, daemon=True, name="reminders").start()
        threading.Thread(target=self._proactive_loop, daemon=True, name="proactive").start()
        if os.name == "nt":
            threading.Thread(target=self._battery_loop, daemon=True, name="battery").start()

    def stopwatch_action(self, act: str = "baslat") -> str:
        a = tr_lower((act or "baslat").strip())
        with self.lock:
            if a in ("baslat", "start", "sifirla"):
                self.sw_start, self.sw_laps = time.time(), []
                return "Kronometre başlatıldı."
            if a in ("tur", "lap"):
                if self.sw_start <= 0:
                    return "Kronometre çalışmıyor (/kronometre baslat)."
                el = time.time() - self.sw_start
                self.sw_laps.append(el)
                return f"Tur #{len(self.sw_laps)}: {int(el) // 60:02d}:{el % 60:05.2f}"
            if a in ("dur", "stop", "bitir"):
                if self.sw_start <= 0:
                    return "Kronometre zaten durmuş."
                el = time.time() - self.sw_start
                self.sw_start = 0.0
                laps_txt = f" | Turlar: {', '.join(f'{x:.1f}s' for x in self.sw_laps)}" if self.sw_laps else ""
                return f"Kronometre durdu: {int(el) // 60:02d}:{el % 60:05.2f}{laps_txt}"
            if self.sw_start > 0:
                el = time.time() - self.sw_start
                return f"Geçen süre: {int(el) // 60:02d}:{el % 60:05.2f} ({len(self.sw_laps)} tur)"
            return "Kronometre hazır."

    def _battery_loop(self):
        class BatStatus(ctypes.Structure):
            _fields_ = [
                ("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte),
                ("BatteryLifePercent", ctypes.c_byte), ("Reserved1", ctypes.c_byte),
                ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong),
            ]
        while get_state("running"):
            try:
                if get_state("battery_alerts"):
                    st = BatStatus()
                    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
                        pct, ac = int(st.BatteryLifePercent), int(st.ACLineStatus)
                        if 0 <= pct <= 100 and (time.time() - self._last_bat_alert) > 1800:
                            if pct <= 20 and ac == 0:
                                self._last_bat_alert = time.time()
                                push_ui_alert(f"Pil seviyesi %{pct} düzeyine düştü, şarj kablosunu takabilirsin.")
                            elif pct >= 100 and ac == 1:
                                self._last_bat_alert = time.time()
                                push_ui_alert("Pil %100 doldu.")
            except Exception:
                pass
            for _ in range(60):
                if not get_state("running"):
                    return
                time.sleep(1)

    def _pop_partial_pomo_locked(self) -> Optional[Tuple[str, int]]:
        if self.pomo_start > 0:
            elapsed_min = int((time.time() - self.pomo_start) // 60)
            subj = self.pomo_subject
            self.pomo_start = 0.0
            if elapsed_min >= 1:
                return (subj, elapsed_min)
        return None

    def start_pomodoro(self, minutes: int = 25, subject: str = "Genel", with_lofi: bool = False) -> str:
        # v35.10: DB/state/ses çağrıları self.lock DIŞINDA yapılır (kilitlenme önlendi).
        with self.lock:
            partial = self._pop_partial_pomo_locked() if self.pomo_timer else None
            if self.pomo_timer:
                self.pomo_timer.cancel()
            self._pomo_gen += 1
            gen = self._pomo_gen
            self.pomo_minutes = max(1, min(180, int(minutes)))
            self.pomo_subject = subject.strip() or "Genel"
            self.pomo_start = time.time()
            self.pomo_end = self.pomo_start + self.pomo_minutes * 60
            self.pomo_timer = threading.Timer(self.pomo_minutes * 60, self._finish_pomo, args=(gen,))
            self.pomo_timer.daemon = True
            self.pomo_timer.start()
            mins_out, subj_out = self.pomo_minutes, self.pomo_subject
        if partial:
            self.memory.log_study(partial[0], partial[1])
        set_state("pomo_progress", 0.01)
        if with_lofi and ENABLE_PC_CONTROL:
            webbrowser.open("https://www.youtube.com/watch?v=jfKfPfyJRdk")
        return f"{mins_out} dakikalık {subj_out} sayacı başlatıldı."

    def record_partial_pomo(self):
        with self.lock:
            partial = self._pop_partial_pomo_locked()
        if partial:
            self.memory.log_study(partial[0], partial[1])

    def stop_pomodoro(self) -> str:
        with self.lock:
            if not self.pomo_timer:
                return "Çalışan sayaç yok."
            self._pomo_gen += 1
            self.pomo_timer.cancel()
            self.pomo_timer = None
            partial = self._pop_partial_pomo_locked()
            self.pomo_end = 0.0
        if partial:
            self.memory.log_study(partial[0], partial[1])
        set_state("pomo_progress", 0.0)
        return "Aktif sayaç durduruldu ve geçen süre kaydedildi."

    def pomo_status(self) -> str:
        with self.lock:
            if self.pomo_timer and time.time() < self.pomo_end:
                rem = int(self.pomo_end - time.time())
                total = max(1, self.pomo_minutes * 60)
                prog = max(0.01, min(1.0, 1.0 - rem / total))
                text = f"{self.pomo_subject}: {rem // 60:02d}:{rem % 60:02d} kaldı."
            else:
                prog = 0.0
                text = "Hazır"
        set_state("pomo_progress", prog)
        return text

    def _finish_pomo(self, gen: int):
        # v35.10: Lock yalnızca durum sıfırlama için tutulur; log_study/speak/earcon lock dışında çalışır.
        with self.lock:
            if gen != self._pomo_gen:
                return
            self.pomo_timer = None
            self.pomo_end = 0.0
            self.pomo_start = 0.0
            subj, mins = self.pomo_subject, self.pomo_minutes
        set_state("pomo_progress", 0.0)
        self.memory.log_study(subj, mins)
        play_earcon("done", force=True)
        push_ui_alert(f"Pomodoro bitti ({mins} dk {subj})! 5 dk mola verip biraz su içebilirsin.")
        threading.Thread(
            target=speak,
            args=(f"Süre doldu! {mins} dakikalık {subj} zamanlayıcısı tamamlandı. 5 dakika mola verip su içmeyi unutma.", True),
            daemon=True,
            name="pomo-speak",
        ).start()

    def start_exam_clock(self, exam_type: str = "TYT") -> str:
        et = (exam_type or "TYT").upper()
        mins = 165 if et == "TYT" else 180
        with self.lock:
            if self.exam_timer:
                self.exam_timer.cancel()
            self._exam_gen += 1
            gen = self._exam_gen
            self.exam_label = f"{et} Deneme ({mins} dk)"
            label = self.exam_label
            self.exam_end = time.time() + mins * 60

            def _on_exam_end():
                with self.lock:
                    if gen != self._exam_gen:
                        return
                    self.exam_timer = None
                    self.exam_end = 0.0
                push_ui_alert(f"{label} süresi doldu!")

            self.exam_timer = threading.Timer(mins * 60, _on_exam_end)
            self.exam_timer.daemon = True
            self.exam_timer.start()
            return f"{label} sayacı başlatıldı."

    def exam_clock_status(self) -> str:
        with self.lock:
            if self.exam_timer and time.time() < self.exam_end:
                rem = int(self.exam_end - time.time())
                return f"{self.exam_label}: {rem // 60:02d}:{rem % 60:02d} kaldı."
            return "Deneme sayacı aktif değil."

    def _reminder_loop(self):
        while get_state("running"):
            reminder_wakeup_event.clear()
            now = time.time()
            pending = self.memory.get_pending_reminders()
            next_due: Optional[float] = None
            for r in pending:
                trig = float(r["trigger_at"])
                if trig <= now:
                    self.memory.trigger_or_snooze_reminder(r["id"], snooze_min=0)
                    play_earcon("ok", force=True)
                    push_ui_alert(f"Hatırlatma: {r['message']}")
                    threading.Thread(
                        target=speak,
                        args=(f"Hatırlatma zamanı: {r['message']}", True),
                        daemon=True,
                        name="reminder-speak",
                    ).start()
                elif next_due is None or trig < next_due:
                    next_due = trig
            if not get_state("running"):
                break
            wait_sec = max(0.2, min(3600.0, next_due - time.time())) if next_due is not None else 60.0
            reminder_wakeup_event.wait(timeout=wait_sec)

    def _proactive_loop(self):
        """Sabah brifingi, Pazar haftalık raporu, fatura/garanti uyarısı, gün sonu yansıtma, GS/F1 30dk & 5dk alarmı."""
        for _ in range(10):
            if not get_state("running"):
                return
            time.sleep(1)
        while get_state("running"):
            now_dt = datetime.now(TR_TZ)
            day_s = now_dt.strftime("%Y-%m-%d")
            if self.pomo_timer:
                self.pomo_status()
            if 8 <= now_dt.hour <= 11 and self._last_morning_day != day_s:
                self._last_morning_day = day_s
                bills = self.memory.get_upcoming_bills(within_days=3)
                bill_note = f" | Yaklaşan {len(bills)} fatura/bakım var." if bills else ""
                tasks = self.memory.get_tasks()
                push_ui_alert(f"Günaydın! Açık {len(tasks)} görev var.{bill_note} (/sabah yazabilirsin)")
            if now_dt.weekday() == 6 and now_dt.hour == 20 and self._last_weekly_day != day_s:
                self._last_weekly_day = day_s
                try:
                    self.memory.generate_weekly_report()
                    push_ui_alert("Haftalık özet raporun gunlukler/ klasörüne kaydedildi (/haftalik_rapor).")
                except Exception:
                    pass
            ref_hr = int(get_state("reflection_hour") or 22)
            if now_dt.hour == ref_hr and self._last_reflect_day != day_s:
                self._last_reflect_day = day_s
                push_ui_alert("Gün sonu yansıtması: Bugünün öne çıkanı neydi? Yarının ilk işi ne? (/yansitma <bugün> | <yarın>)")
            if ENABLE_AUTO_SPORTS_ALERTS:
                with self.lock:
                    evs = list(self.gs_events)
                    f1_dt, f1_nm = self.f1_next_dt, self.f1_next_name
                if f1_dt:
                    evs.append({"dt": f1_dt, "name": f"F1: {f1_nm}"})
                if len(self._alerted_events) > 200:
                    self._alerted_events.clear()
                for ev in evs:
                    rem_min = (ev["dt"] - now_dt).total_seconds() / 60.0
                    for thresh in (30, 5):
                        key = f"{ev['name']}_{thresh}_{ev['dt'].strftime('%Y%m%d%H%M')}"
                        if (thresh - 2) <= rem_min <= (thresh + 1) and key not in self._alerted_events:
                            self._alerted_events.add(key)
                            push_ui_alert(f"{ev['name']} başlamasına ~{thresh} dakika kaldı!")
            for _ in range(30):
                if not get_state("running"):
                    return
                time.sleep(1)

    def get_yks_countdown(self) -> str:
        target_str = str(get_state("yks_target_date") or YKS_TARGET_DATE)
        try:
            target = datetime.strptime(target_str, "%Y-%m-%d %H:%M").replace(tzinfo=TR_TZ)
        except ValueError:
            target = datetime.strptime(YKS_TARGET_DATE, "%Y-%m-%d %H:%M").replace(tzinfo=TR_TZ)
        diff = target - datetime.now(TR_TZ)
        if diff.total_seconds() <= 0:
            return "Hedef sınav zamanı geldi!"
        return f"Hedef tarihe {diff.days} gün, {diff.seconds // 3600} saat, {(diff.seconds % 3600) // 60} dakika kaldı."

    def get_weather(self, city: str = "") -> str:
        raw_c = (city.strip() or get_state("default_city") or DEFAULT_CITY).split(",")[0].strip()
        try:
            g_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(raw_c)}&count=1&language=tr&format=json"
            with urllib.request.urlopen(g_url, timeout=7) as r:
                res = json.loads(r.read().decode()).get("results") or []
            if not res:
                return f"'{raw_c}' konumu bulunamadı."
            lat, lon, disp = res[0]["latitude"], res[0]["longitude"], res[0].get("name", raw_c)
            w_url = (
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m"
                "&daily=precipitation_probability_max&timezone=Europe%2FIstanbul&forecast_days=1"
            )
            with urllib.request.urlopen(w_url, timeout=7) as r2:
                wx = json.loads(r2.read().decode())
            cur = wx.get("current", {})
            temp, feels = cur.get("temperature_2m", 0), cur.get("apparent_temperature", 0)
            wcode = int(cur.get("weather_code", 0))
            rain_p = (wx.get("daily", {}).get("precipitation_probability_max") or [0])[0]
            eff = (
                "storm" if wcode in (95, 96, 99)
                else ("rain" if wcode in (51, 53, 55, 61, 63, 65, 80, 81, 82)
                      else ("snow" if wcode in (71, 73, 75) else ("sun" if wcode in (0, 1) else "none")))
            )
            set_state("weather_effect", eff)
            advice = (
                "Yanına şemsiye al." if (eff in ("rain", "storm") or rain_p >= 50)
                else ("Kalın mont giy." if temp <= 11 else ("İnce bir ceket yeterli." if temp <= 19 else "Hava gayet ideal."))
            )
            summary = f"{disp} {temp:.0f}°C (hissedilen {feels:.0f}°C), yağış %{rain_p}. {advice}"
            set_state("last_weather_summary", summary)
            return summary
        except Exception as e:
            return f"Hava durumu alınamadı: {e}"

    def _load_gs_cache(self):
        if os.path.exists(GS_CACHE_FILE):
            try:
                with open(GS_CACHE_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
                with self.lock:
                    self.gs_cache = d.get("text", "")
                    self.gs_updated = float(d.get("updated", 0.0))
            except Exception:
                pass

    def get_gs_info(self, mode: str = "fixtures") -> str:
        headers = {"User-Agent": "Mozilla/5.0"}
        if mode == "live":
            for lg in ("tur.1", "uefa.champions", "uefa.europa"):
                try:
                    req = urllib.request.Request(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard", headers=headers)
                    with urllib.request.urlopen(req, timeout=6) as r:
                        data = json.loads(r.read().decode())
                    for ev in data.get("events", []):
                        from profile_config import get_favorite_clubs as _gfc
                        _clubs_l = [c.lower() for c in _gfc()]
                        if _clubs_l and any(c in (ev.get("name", "")).lower() for c in _clubs_l):
                            comps = (ev.get("competitions") or [{}])[0].get("competitors", [])
                            if len(comps) >= 2:
                                return f"{comps[0]['team']['shortDisplayName']} {comps[0].get('score', 0)} - {comps[1].get('score', 0)} {comps[1]['team']['shortDisplayName']}"
                except Exception:
                    continue
            from profile_config import get_favorite_clubs as _gfc
            _cname = (_gfc() or ["seçili kulüp"])[0]
            return f"Şu an canlı {_cname} maçı bulunamadı."

        with self.lock:
            if self.gs_cache and (time.time() - self.gs_updated) <= 43200:
                return self.gs_cache

        lines = []
        parsed_evs = []
        for lg in ("tur.1", "uefa.champions", "uefa.europa"):
            try:
                req = urllib.request.Request(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/teams", headers=headers)
                with urllib.request.urlopen(req, timeout=6) as r:
                    teams = json.loads(r.read().decode())
                gs_id = next(
                    (t["team"]["id"] for sp in teams.get("sports", []) for l in sp.get("leagues", []) for t in l.get("teams", []) if any(c.lower() in t["team"]["displayName"].lower() for c in (__import__("profile_config").get_favorite_clubs() or []))),
                    None
                )
                if not gs_id:
                    continue
                req2 = urllib.request.Request(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/teams/{gs_id}/schedule?fixture=true", headers=headers)
                with urllib.request.urlopen(req2, timeout=6) as r2:
                    sched = json.loads(r2.read().decode())
                for ev in sched.get("events", []):
                    dt = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(TR_TZ)
                    if dt >= datetime.now(TR_TZ) - timedelta(hours=2):
                        nm = ev.get("shortName", "Maç")
                        lines.append((dt, f"{dt.strftime('%d.%m.%Y %H:%M')} - {nm}"))
                        parsed_evs.append({"dt": dt, "name": f"GS: {nm}"})
            except Exception:
                continue
        lines.sort(key=lambda x: x[0])
        if lines:
            new_cache = "\n".join(x[1] for x in lines[:8])
            now_ts = time.time()
            with self.lock:
                self.gs_cache, self.gs_updated, self.gs_events = new_cache, now_ts, parsed_evs[:6]
            try:
                with open(GS_CACHE_FILE, "w", encoding="utf-8") as f:
                    json.dump({"updated": now_ts, "text": new_cache}, f, ensure_ascii=False)
            except Exception:
                pass
            return new_cache
        with self.lock:
            return self.gs_cache or "Galatasaray fikstürü şu an çekilemedi."

    def get_gs_matchday_summary(self) -> str:
        live_txt = self.get_gs_info("live")
        if "canlı Galatasaray maçı bulunamadı" not in live_txt:
            return f"Canlı GS maçı: {live_txt}"
        sched_txt = self.get_gs_info("fixtures")
        today_str = datetime.now(TR_TZ).strftime("%d.%m.%Y")
        for line in sched_txt.splitlines():
            if line.startswith(today_str):
                return f"Bugün GS maç günü: {line}"
        return f"Bugün GS maçı görünmüyor. Sıradaki maç: {sched_txt.splitlines()[0] if sched_txt else 'Fikstür bilgisi yok.'}"

    def get_f1_next(self) -> str:
        try:
            req = urllib.request.Request("https://api.jolpi.ca/ergast/f1/current/next.json", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=7) as r:
                races = json.loads(r.read().decode()).get("MRData", {}).get("RaceTable", {}).get("Races", [])
            if not races:
                return "Yaklaşan F1 yarışı bulunamadı."
            rc = races[0]
            dt = datetime.fromisoformat(f"{rc['date']}T{(rc.get('time') or '13:00:00Z').replace('Z', '+00:00')}").astimezone(TR_TZ)
            with self.lock:
                self.f1_next_dt, self.f1_next_name = dt, rc["raceName"]
            return f"Sıradaki F1: {rc['raceName']} ({rc['Circuit']['circuitName']}) - {dt.strftime('%d.%m.%Y %H:%M')} TSİ."
        except Exception as e:
            return f"F1 takvimi alınamadı: {e}"


# =========================================================
# 5. SAHNE / RUTİN SİSTEMİ
# =========================================================
def run_scene(scene_name: str, suite: TimerAndSportsSuite) -> str:
    key = tr_lower((scene_name or "").strip())
    alias = {"çalışma": "calisma", "study": "calisma", "maç": "mac", "gs": "mac", "movie": "film", "sleep": "uyku"}
    key = alias.get(key, key)
    sc = SCENES.get(key)
    if not sc:
        return f"Geçersiz sahne. Kullanılabilir: {', '.join(SCENES.keys())}."
    logs = []
    for proc in sc.get("close_apps", []):
        if ENABLE_PC_CONTROL and os.name == "nt":
            logs.append(safe_kill_process(proc))
    if "binaural" in sc:
        logs.append(set_binaural_beats(sc["binaural"]))
    if "ambient" in sc:
        logs.append(set_ambient_sound(sc["ambient"]))
    if "theme" in sc:
        set_state("eye_theme", sc["theme"])
    if "profile" in sc:
        logs.append(apply_voice_profile(sc["profile"]))
    if "style" in sc:
        set_state("reply_style", sc["style"])
    if "silent" in sc:
        set_state("silent_mode", bool(sc["silent"]))
        set_state("voice_enabled", get_state("comm_mode") == "text_voice" and not sc["silent"])
    if "spoiler" in sc:
        settings.spoiler_protection = bool(sc["spoiler"])
    if "gs_matchday" in sc:
        set_state("gs_matchday", bool(sc["gs_matchday"]))
    if "brightness" in sc:
        logs.append(set_brightness_win(int(sc["brightness"])))
    if "pomo_min" in sc:
        logs.append(suite.start_pomodoro(int(sc["pomo_min"]), sc["label"]))
    save_settings_atomic()
    return f"{sc['label']} aktif edildi!\n- " + "\n- ".join(logs)


# =========================================================
# 6. AKTİF PENCERE İZLEYİCİ (DND) & İNDİRİLENLER İZLEYİCİ
# =========================================================
class ActiveWindowMonitor:
    """Aktif pencereye göre DND (oyun/film) ve VS Code algılama."""

    GAME_WORDS = ("valorant", "counter-strike", "cs2", "league of legends", "elden ring", "vlc", "netflix", "prime video")

    def __init__(self):
        if os.name == "nt" and ENABLE_WINDOW_MONITOR:
            threading.Thread(target=self._loop, daemon=True, name="win-monitor").start()

    @staticmethod
    def _get_foreground_title() -> str:
        try:
            u32 = ctypes.windll.user32
            hwnd = u32.GetForegroundWindow()
            if not hwnd:
                return ""
            ln = u32.GetWindowTextLengthW(hwnd)
            if ln <= 0:
                return ""
            buf = ctypes.create_unicode_buffer(ln + 1)
            u32.GetWindowTextW(hwnd, buf, ln + 1)
            return buf.value
        except Exception:
            return ""

    def _loop(self):
        while get_state("running"):
            title = self._get_foreground_title()
            low = tr_lower(title)
            set_state("active_window_name", title[:80])
            settings.dnd_active = any(w in low for w in self.GAME_WORDS)
            for _ in range(5):
                if not get_state("running"):
                    return
                time.sleep(1)


class DownloadsWatcher:
    """Downloads klasörüne yeni PDF/görsel düştüğünde öneri üretir."""

    def __init__(self):
        self._dl_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self._known = set()
        if ENABLE_DOWNLOADS_WATCHER and os.path.isdir(self._dl_dir):
            try:
                self._known = set(os.listdir(self._dl_dir))
            except Exception:
                pass
        threading.Thread(target=self._loop, daemon=True, name="dl-watcher").start()

    def _loop(self):
        while get_state("running"):
            try:
                cur = set(os.listdir(self._dl_dir))
                added = cur - self._known
                self._known = cur
                for fn in added:
                    ext = os.path.splitext(fn)[1].lower()
                    if ext in (".pdf", ".png", ".jpg", ".jpeg", ".webp"):
                        push_ui_alert(f'Yeni dosya indirildi: {fn} — Özetlemek için /dosya "{os.path.join(self._dl_dir, fn)}"')
            except Exception:
                pass
            for _ in range(15):
                if not get_state("running"):
                    return
                time.sleep(1)


# =========================================================
# 7. OTOMASYON MOTORU & NÖROENDOKRİN MOTOR
# =========================================================
class AutomationRuleEngine:
    VALID_TRIGGERS = ("time_hhmm", "weather_rain", "battery_low", "idle_minutes", "manual")

    def __init__(self, memory):
        self.memory = memory
        self._last_fired: Dict[int, float] = {}
        self._seed_defaults()
        threading.Thread(target=self._loop, daemon=True, name="automation").start()

    def _seed_defaults(self):
        defaults = [
            ("gece_odak", "time_hhmm", "23:30", [{"type": "voice_profile", "value": "gece"}], 43200, 1),
            ("yagmur_tema", "weather_rain", "rain", [{"type": "eye_theme", "value": "camgobegi"}], 7200, 1),
            ("pil_koruma", "battery_low", "20", [{"type": "voice_profile", "value": "sakin"}], 3600, 1),
        ]
        with self.memory.lock:
            for nm, tt, tv, acts, cd, en in defaults:
                self.memory.conn.execute(
                    "INSERT OR IGNORE INTO automation_rules (name, trigger_type, trigger_value, actions_json, cooldown_sec, enabled, fire_count, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                    (nm, tt, tv, json.dumps(acts, ensure_ascii=False), cd, en, time.time())
                )
            self.memory.conn.commit()

    def add_rule(self, name: str, trigger_type: str, trigger_value: str, actions: list) -> str:
        rk = tr_lower(name.strip()).replace(" ", "_")
        if not rk:
            return "Geçerli bir kural adı girin."
        with self.memory.lock:
            self.memory.conn.execute(
                "INSERT OR REPLACE INTO automation_rules (name, trigger_type, trigger_value, actions_json, cooldown_sec, enabled, fire_count, created_at) "
                "VALUES (?, ?, ?, ?, 1800, 1, 0, ?)",
                (rk, trigger_type, trigger_value, json.dumps(actions, ensure_ascii=False), time.time())
            )
            self.memory.conn.commit()
        return f"Otomasyon kuralı '{rk}' kaydedildi."

    def toggle_rule(self, name: str, enabled: bool) -> str:
        rk = tr_lower(name.strip()).replace(" ", "_")
        with self.memory.lock:
            cur = self.memory.conn.execute("UPDATE automation_rules SET enabled = ? WHERE name = ?", (1 if enabled else 0, rk))
            self.memory.conn.commit()
        return f"Kural '{rk}' {'açıldı' if enabled else 'kapatıldı'}." if cur.rowcount else f"Kural '{rk}' bulunamadı."

    def execute_actions(self, actions: list) -> List[str]:
        logs = []
        for act in actions:
            t, v = tr_lower(str(act.get("type", ""))), str(act.get("value", ""))
            if t == "voice_profile":
                logs.append(apply_voice_profile(v))
            elif t == "eye_theme" and v in EYE_THEMES:
                set_state("eye_theme", v)
                save_settings_atomic()
                logs.append(f"Tema->{v}")
            elif t == "ambient":
                logs.append(set_ambient_sound(v))
            elif t == "speak" and v:
                threading.Thread(target=speak, args=(v, True), daemon=True).start()
                logs.append("Sesli uyarı")
        return logs

    def run_rule_now(self, name: str) -> str:
        rk = tr_lower(name.strip()).replace(" ", "_")
        with self.memory.lock:
            row = self.memory.conn.execute("SELECT id, actions_json FROM automation_rules WHERE name = ?", (rk,)).fetchone()
        if not row:
            return f"Kural '{rk}' bulunamadı."
        res = self.execute_actions(json.loads(row[1]) if row[1] else [])
        with self.memory.lock:
            self.memory.conn.execute("UPDATE automation_rules SET fire_count = fire_count + 1 WHERE id = ?", (row[0],))
            self.memory.conn.commit()
        return f"Kural '{rk}' çalıştırıldı: " + (" | ".join(res) if res else "tamam")

    def list_rules(self) -> str:
        with self.memory.lock:
            rows = self.memory.conn.execute("SELECT name, trigger_type, trigger_value, enabled, fire_count FROM automation_rules ORDER BY id ASC").fetchall()
        if not rows:
            return "Kayıtlı otomasyon kuralı yok."
        return "Otomasyon Kuralları: " + " | ".join(f"{r[0]} [{'AÇIK' if r[3] else 'KAPALI'} | {r[1]}={r[2]} ({r[4]}x)]" for r in rows)

    @staticmethod
    def _read_battery_status() -> Optional[Tuple[int, bool]]:
        if os.name != "nt":
            return None
        try:
            class _BatS(ctypes.Structure):
                _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte), ("pct", ctypes.c_byte), ("r1", ctypes.c_byte), ("lt", ctypes.c_ulong), ("flt", ctypes.c_ulong)]
            st = _BatS()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)) and st.flag != 128 and 0 <= st.pct <= 100:
                return int(st.pct), (st.ac == 1)
        except Exception:
            pass
        return None

    def _loop(self):
        for _ in range(15):
            if not get_state("running"):
                return
            time.sleep(1)
        while get_state("running"):
            now = time.time()
            now_hhmm = datetime.now(TR_TZ).strftime("%H:%M")
            cur_wef = get_state("weather_effect")
            bat_info = self._read_battery_status()
            idle_mins = (now - float(get_state("last_user_activity_ts") or now)) / 60.0
            with self.memory.lock:
                rows = self.memory.conn.execute("SELECT id, trigger_type, trigger_value, actions_json, cooldown_sec FROM automation_rules WHERE enabled = 1").fetchall()
            for rid, tt, tv, ajson, cd in rows:
                if (now - self._last_fired.get(rid, 0.0)) < max(60, int(cd)):
                    continue
                tv_clean = (tv or "").strip()
                matched = (
                    (tt == "time_hhmm" and tv_clean == now_hhmm)
                    or (tt == "weather_rain" and cur_wef == "rain")
                    or (tt == "battery_low" and bat_info is not None and tv_clean.isdigit() and (not bat_info[1]) and bat_info[0] <= int(tv_clean))
                    or (tt == "idle_minutes" and tv_clean.isdigit() and idle_mins >= float(tv_clean))
                )
                if matched:
                    self._last_fired[rid] = now
                    try:
                        self.execute_actions(json.loads(ajson))
                        with self.memory.lock:
                            self.memory.conn.execute("UPDATE automation_rules SET fire_count = fire_count + 1 WHERE id = ?", (rid,))
                            self.memory.conn.commit()
                    except Exception:
                        pass
            for _ in range(20):
                if not get_state("running"):
                    return
                time.sleep(1)


class AdvancedNeuroEndocrineEngine:
    CHANNELS = ("dopamine", "cortisol", "adrenaline", "serotonin", "oxytocin", "adenosine", "endorphin", "melatonin", "norepinephrine", "gaba")
    BASELINES = {"dopamine": 0.52, "cortisol": 0.16, "adrenaline": 0.06, "serotonin": 0.65, "oxytocin": 0.40, "adenosine": 0.12, "endorphin": 0.45, "melatonin": 0.15, "norepinephrine": 0.30, "gaba": 0.58}

    def __init__(self, memory):
        self.memory = memory
        self.lock = threading.RLock()
        self.state = dict(self.BASELINES)
        self.last_tick = time.time()
        self.interaction_count = 0
        with self.memory.lock:
            self.memory.conn.execute(
                "CREATE TABLE IF NOT EXISTS neuro_endocrine_state (id INTEGER PRIMARY KEY CHECK (id = 1), state_json TEXT NOT NULL, interactions INTEGER DEFAULT 0, updated_at REAL NOT NULL)"
            )
            self.memory.conn.commit()
        self._load_persisted()

    def _load_persisted(self):
        with self.memory.lock:
            row = self.memory.conn.execute("SELECT state_json, interactions, updated_at FROM neuro_endocrine_state WHERE id = 1").fetchone()
        if row:
            try:
                loaded = json.loads(row[0])
                for ch in self.CHANNELS:
                    if ch in loaded:
                        self.state[ch] = self._clamp(float(loaded[ch]))
                self.interaction_count = int(row[1] or 0)
                self.last_tick = float(row[2] or time.time())
            except Exception:
                pass

    def _persist_snapshot(self, state_snap: Dict[str, float], count_snap: int):
        try:
            with self.memory.lock:
                self.memory.conn.execute(
                    "INSERT INTO neuro_endocrine_state (id, state_json, interactions, updated_at) VALUES (1, ?, ?, ?) "
                    "ON CONFLICT(id) DO UPDATE SET state_json=excluded.state_json, interactions=excluded.interactions, updated_at=excluded.updated_at",
                    (json.dumps(state_snap), count_snap, time.time())
                )
                self.memory.conn.commit()
        except Exception:
            pass

    @staticmethod
    def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
        return max(lo, min(hi, float(v)))

    def is_enabled(self) -> bool:
        return bool(get_state("neuro_enabled"))

    def set_enabled(self, enabled: bool) -> str:
        val = bool(enabled)
        set_state("neuro_enabled", val)
        save_settings_atomic()
        with self.lock:
            snap = dict(self.state)
            cnt = self.interaction_count
        self._persist_snapshot(snap, cnt)
        return "Nöroendokrin motor AÇIK (True)." if val else "Nöroendokrin motor KAPALI (False)."

    def tick_homeostasis(self):
        if not self.is_enabled():
            return
        with self.lock:
            now = time.time()
            dt = max(0.0, min(7200.0, now - self.last_tick))
            self.last_tick = now
            hr = datetime.now(TR_TZ).hour
            is_night = hr >= 23 or hr < 6
            for ch in self.CHANNELS:
                target = (0.60 if is_night else (0.25 if hr >= 20 else 0.12)) if ch == "adenosine" else ((0.78 if is_night else (0.42 if hr >= 21 else 0.08)) if ch == "melatonin" else self.BASELINES[ch])
                rate = 0.04 if ch in ("adrenaline", "norepinephrine") else (0.004 if ch in ("dopamine", "endorphin") else 0.0014)
                self.state[ch] = self._clamp(self.state[ch] + (target - self.state[ch]) * (1.0 - math.exp(-rate * dt)))
            snap = dict(self.state)
            cnt = self.interaction_count
        self._persist_snapshot(snap, cnt)

    def observe_interaction(self, user_text: str, reply_text: str = ""):
        if not self.is_enabled():
            return
        self.tick_homeostasis()
        low = tr_lower(user_text or "")
        with self.lock:
            self.interaction_count += 1
            if any(k in low for k in ("harika", "süper", "teşekkür", "sağol", "başardım", "rahatladım")):
                for ch, d in (("dopamine", 0.08), ("endorphin", 0.07), ("serotonin", 0.05), ("oxytocin", 0.04), ("gaba", 0.04), ("cortisol", -0.04)):
                    self.state[ch] = self._clamp(self.state[ch] + d)
            if any(k in low for k in ("hata", "bozuldu", "yetişmiyor", "stres", "panik", "geç kaldım", "sorun", "acil")):
                for ch, d in (("cortisol", 0.09), ("adrenaline", 0.07), ("norepinephrine", 0.06), ("gaba", -0.03)):
                    self.state[ch] = self._clamp(self.state[ch] + d)
            snap = dict(self.state)
            cnt = self.interaction_count
        self._persist_snapshot(snap, cnt)
        if cnt % 3 == 0:
            threading.Thread(target=self._async_tune, args=(user_text, reply_text), daemon=True).start()

    def _async_tune(self, user_text: str, reply_text: str):
        neuro_keys = ai_router.get_active_keys(for_neuro=True)
        if not neuro_keys:
            return
        prompt = (
            'Tek satır JSON döndür (-0.15..+0.15): {"d":0,"c":0,"a":0,"s":0,"o":0,"ad":0,"e":0,"m":0,"n":0,"g":0}\n'
            f"U: {(user_text or '')[:200]}\nA: {(reply_text or '')[:200]}"
        )
        mapping = {"d": "dopamine", "c": "cortisol", "a": "adrenaline", "s": "serotonin", "o": "oxytocin", "ad": "adenosine", "e": "endorphin", "m": "melatonin", "n": "norepinephrine", "g": "gaba"}
        for k in neuro_keys:
            try:
                cli = genai.Client(api_key=k)
                res = neuro_executor.submit(cli.models.generate_content, model=NEURO_MODEL, contents=prompt).result(timeout=8)
                m = re.search(r"\{.*\}", (getattr(res, "text", None) or "").strip(), flags=re.S)
                if m:
                    obj = json.loads(m.group(0))
                    with self.lock:
                        for sk, fk in mapping.items():
                            if sk in obj:
                                self.state[fk] = self._clamp(self.state[fk] + max(-0.15, min(0.15, float(obj[sk]))))
                        snap = dict(self.state)
                        cnt = self.interaction_count
                    self._persist_snapshot(snap, cnt)
                    return
            except Exception:
                continue

    def dominant_profile(self) -> Tuple[str, str]:
        self.tick_homeostasis()
        with self.lock:
            s = dict(self.state)
        if s["melatonin"] >= 0.72 or s["adenosine"] >= 0.68:
            return ("UYKUYA EĞİLİMLİ / SAKİN", "Yormayan, sade ve kısa bir üslup kullan.")
        if s["adrenaline"] >= 0.65 or s["cortisol"] >= 0.68 or s["norepinephrine"] >= 0.68:
            return ("TEMKİNLİ / ODAKLI", "Sakin, kısa ve net bir ton kullan.")
        if s["dopamine"] >= 0.72 or s["endorphin"] >= 0.72:
            return ("ENERJİK / ÜRETKEN", "Akıcı, canlı ve yapıcı bir ton kullan.")
        return ("DENGELİ", "Doğal ve net bir ton kullan.")

    def prompt_directive(self) -> str:
        if not self.is_enabled():
            return ""
        lbl, hint = self.dominant_profile()
        return f"\nNÖROENDOKRİN DURUM ({lbl}): {hint}"

    def status_report(self) -> str:
        lbl, _ = self.dominant_profile()
        with self.lock:
            s = {k: round(v, 2) for k, v in self.state.items()}
            cnt = self.interaction_count
        return (
            f"Nöroendokrin: {'AÇIK' if self.is_enabled() else 'KAPALI'} | Durum: {lbl} | Etkileşim: {cnt}\n"
            f"Dop:{s['dopamine']} Kor:{s['cortisol']} Adr:{s['adrenaline']} Ser:{s['serotonin']} Oks:{s['oxytocin']} "
            f"Adz:{s['adenosine']} End:{s['endorphin']} Mel:{s['melatonin']} Nor:{s['norepinephrine']} GABA:{s['gaba']}"
        )


_NEURO_ENGINE: Optional[AdvancedNeuroEndocrineEngine] = None
_AUTO_ENGINE: Optional[AutomationRuleEngine] = None


def get_neuro_engine(memory) -> AdvancedNeuroEndocrineEngine:
    global _NEURO_ENGINE
    if _NEURO_ENGINE is None:
        _NEURO_ENGINE = AdvancedNeuroEndocrineEngine(memory)
    return _NEURO_ENGINE


def get_auto_engine(memory) -> AutomationRuleEngine:
    global _AUTO_ENGINE
    if _AUTO_ENGINE is None:
        _AUTO_ENGINE = AutomationRuleEngine(memory)
    return _AUTO_ENGINE


# =========================================================
# 8. SELF-TEST (/self_test)
# =========================================================
def run_self_test(memory) -> str:
    checks = []
    try:
        with memory.lock:
            memory.conn.execute("SELECT 1").fetchone()
        checks.append(f"[OK] SQLite WAL (FTS5: {'Var' if memory.has_fts5 else 'Yok'})")
    except Exception as e:
        checks.append(f"[HATA] SQLite: {e}")
    if os.name == "nt":
        s = "jarvis_selftest_123"
        enc = dpapi_protect_text(s)
        dec = dpapi_unprotect_text(enc)
        checks.append("[OK] DPAPI şifreleme/çözme" if (enc.startswith("DPAPI:") and dec == s) else "[HATA] DPAPI")
    else:
        checks.append("[ATLA] DPAPI (Windows dışı)")
    checks.append("[OK] safe_eval_math + DoS koruması" if ("69.0" in safe_eval_math("(12*5)+sqrt(81)") and "hatası" in safe_eval_math("9**9**9").lower()) else "[HATA] safe_eval_math")
    checks.append(f"[OK] Modüller -> Pygame:{HAS_PYGAME} PyAudio:{HAS_PYAUDIO} PIL:{HAS_PIL} PDF:{HAS_PYPDF}")
    checks.append(f"[{'OK' if check_network_quick(timeout=1.5) else 'UYARI'}] Dış internet bağlantısı")
    keys = ai_router.get_active_keys()
    checks.append(f"[{'OK' if keys else 'HATA'}] API anahtar sayısı: {len(keys)}")
    return "Sistem Sağlık Testi (/self_test):\n" + "\n".join(checks)


# =========================================================
# 9. BİRLEŞİK AI ARAÇLARI (+ EKLENTİ & MCP ARAÇLARI)
# =========================================================
def build_unified_tools(memory, suite: TimerAndSportsSuite, live_mgr):
    def _unknown(label: str, got: str, valid: tuple) -> str:
        return (
            f"Bilinmeyen {label} işlemi: '{got}'. "
            f"Geçerli işlemler: {', '.join(valid)}"
        )

    def net_kaydet(
        sinav_turu: str = "TYT",
        ders: str = "Genel",
        dogru: int = 0,
        yanlis: int = 0,
        hedef_net: float = 0.0,
    ) -> str:
        """TYT/AYT deneme veya branş netini veritabanına kaydeder."""
        net = memory.add_exam(sinav_turu or "TYT", ders or "Genel", dogru, yanlis, target_net=hedef_net)
        tgt_txt = f" (Hedef: {hedef_net:.2f}, Fark: {net - hedef_net:+.2f})" if hedef_net > 0 else ""
        return f"{sinav_turu.upper()} {ders} kaydedildi: {dogru} doğru, {yanlis} yanlış -> {net} net{tgt_txt}."

    def robot_kontrol(aksiyon: str, sure_sn: float = 2.5, hiz: int = 0) -> str:
        """Robot gövdesi hareketi, makro veya OLED göz teması/şekli/ifadesi kontrolü."""
        a = tr_lower(aksiyon.strip())
        if a == "devriye":
            return robot_bridge.run_sequence([("forward", 1.5), ("right", 0.6), ("forward", 1.5), ("left", 0.6)], label="devriye")
        if a == "selam_ver":
            return run_saved_macro("selam")
        if a.startswith("makro_"):
            return run_saved_macro(a.replace("makro_", "", 1))
        if a.startswith("tema_"):
            t = a.replace("tema_", "").replace("yesil", "neon_yesil")
            if t in EYE_THEMES:
                set_state("eye_theme", t)
                save_settings_atomic()
                return f"Göz teması {t} yapıldı."
        if a.startswith("sekil_"):
            s = a.replace("sekil_", "")
            if s in EYE_SHAPES:
                set_state("eye_shape", s)
                save_settings_atomic()
                return f"Göz şekli {s} yapıldı."
        if a.startswith("ifade_"):
            m = a.replace("ifade_", "")
            if m in EYE_MOODS:
                set_state("eye_mood", m)
                save_settings_atomic()
                return f"Göz ifadesi {m} yapıldı."
        return robot_bridge.move(a, duration_sec=sure_sn, speed=hiz if hiz > 0 else None)

    def ders_ve_sinav(
        islem: str,
        arg1: str = "",
        arg2: str = "",
        arg3: str = "",
        sayi1: int = 0,
        sayi2: int = 0,
    ) -> str:
        """Ders/YKS işlemleri. Geçerli islem değerleri:
        pomo_baslat, pomo_dur, pomo_durum, kronometre, gunluk_plan, calisma_ozet,
        yks_geri_sayim, deneme_saat_baslat, deneme_saat_durum, konu_tamamla,
        konu_durum, zayif_konular, tekrar_kuyruk, not_ara, hatali_soru_ekle,
        hatali_soru_listele, net_hesapla, net_kaydet, net_analiz, not_listele,
        ekran_soru_coz, durum, listele, test.
        """
        valid = (
            "pomo_baslat", "pomo_dur", "pomo_durum", "kronometre", "gunluk_plan",
            "calisma_ozet", "yks_geri_sayim", "deneme_saat_baslat", "deneme_saat_durum",
            "konu_tamamla", "konu_durum", "zayif_konular", "tekrar_kuyruk", "not_ara",
            "hatali_soru_ekle", "hatali_soru_listele", "net_hesapla", "net_kaydet",
            "net_analiz", "not_listele", "ekran_soru_coz",
        )
        aliases = {
            "durum": "calisma_ozet",
            "test": "yks_geri_sayim",
            "ozet": "calisma_ozet",
            "listele": "not_listele",
        }
        raw_op = tr_lower((islem or "").strip())
        op = aliases.get(raw_op, raw_op)

        if op == "pomo_baslat":
            return suite.start_pomodoro(sayi1 or 25, arg1 or "Genel", with_lofi=("lofi" in tr_lower(arg2)))
        if op == "pomo_dur":
            return suite.stop_pomodoro()
        if op == "pomo_durum":
            return suite.pomo_status()
        if op == "kronometre":
            return suite.stopwatch_action(arg1 or "durum")
        if op == "gunluk_plan":
            tasks = memory.get_tasks()
            t_str = ", ".join(t["title"] for t in tasks[:6]) if tasks else "Genel tekrar"
            return ai_router.generate(f"Açık görevler: {t_str}. Odak: {arg1 or 'dengeli gün'}. Saatlik 4-5 maddelik kısa plan oluştur.", fast=True)
        if op == "calisma_ozet":
            return memory.get_study_summary(sayi1 or 7)
        if op == "yks_geri_sayim":
            return suite.get_yks_countdown()
        if op == "deneme_saat_baslat":
            return suite.start_exam_clock(arg1 or "TYT")
        if op == "deneme_saat_durum":
            return suite.exam_clock_status()
        if op == "konu_tamamla":
            return memory.set_topic_status("TYT", arg1 or "Genel", arg2 or str(sayi1 or ""), done=True)
        if op == "konu_durum":
            return memory.topic_progress_summary()
        if op == "zayif_konular":
            return memory.get_weak_topics_report()
        if op == "tekrar_kuyruk":
            cards = memory.due_srs_cards(5)
            return "\n".join(f"#{c['id']} [{c['topic']}] {c['front']}" for c in cards) if cards else "Bugün vadesi gelen tekrar kartı yok."
        if op == "not_ara":
            return format_rag_results(memory, arg1)
        if op == "hatali_soru_ekle":
            return memory.add_mistake(arg1 or "Genel", arg2 or "Genel", arg3 or "dikkat", note=str(sayi1 or ""))
        if op == "hatali_soru_listele":
            return memory.list_mistakes(arg1)
        if op == "net_hesapla":
            return f"Hesaplanan net: {round(sayi1 - sayi2 / 4.0, 2)}"
        if op == "net_kaydet":
            return net_kaydet(arg1 or "TYT", arg2 or "Genel", sayi1, sayi2)
        if op == "net_analiz":
            return memory.analyze_exams(arg1)
        if op == "not_listele":
            files = [f for f in os.listdir(NOTES_DIR) if f.lower().endswith((".pdf", ".txt", ".md"))]
            return "Not dosyaları: " + (", ".join(files) if files else "Henüz dosya yok.")
        if op == "ekran_soru_coz":
            if not HAS_PIL:
                return "Ekran sorusu özelliği için Pillow kurulu değil (pip install pillow)."
            img = crop_screen_region(ImageGrab.grab(), arg2 or "orta")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            res = ai_router.generate_raw([types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png"), arg1 or "Ekrandaki soruyu düz Türkçe ile açıkla."], timeout=22)
            return getattr(res, "text", None) or "Çözüm üretilemedi."
        return _unknown("ders_ve_sinav", islem, valid)

    def hafiza_ve_gorev(islem: str, metin: str = "", ekstra: str = "", dakika: int = 0) -> str:
        """Hafıza, görev, hatırlatıcı ve not işlemleri. Geçerli islem değerleri:
        izleme_kaydet, izleme_listele, bilgi_kaydet, bilgi_sil, bilgi_listele,
        kural_ekle, gorev_ekle, gorev_listele, gorev_tamamla, hatirlatici_kur,
        hatirlatici_listele, gecmis_ara, hizli_not_ekle, sohbet_disa_aktar,
        listele, durum, test.
        """
        valid = (
            "izleme_kaydet", "izleme_listele", "bilgi_kaydet", "bilgi_sil", "bilgi_listele",
            "kural_ekle", "gorev_ekle", "gorev_listele", "gorev_tamamla", "hatirlatici_kur",
            "hatirlatici_listele", "gecmis_ara", "hizli_not_ekle", "sohbet_disa_aktar",
        )
        aliases = {
            "listele": "gorev_listele",
            "durum": "gorev_listele",
            "test": "bilgi_listele",
        }
        raw_op = tr_lower((islem or "").strip())
        op = aliases.get(raw_op, raw_op)

        if op == "izleme_kaydet":
            return memory.set_watch_spot(metin, ekstra)
        if op == "izleme_listele":
            return memory.get_watch_spots(metin)
        if op == "bilgi_kaydet":
            memory.add_fact(metin)
            return f"Hafızaya kaydedildi: {metin}"
        if op == "bilgi_sil":
            return f"{memory.delete_fact(metin)} kayıt hafızadan silindi."
        if op == "bilgi_listele":
            f = memory.get_facts()
            return "Kayıtlı bilgiler: " + (" | ".join(f) if f else "Boş.")
        if op == "kural_ekle":
            memory.add_rule(metin)
            return f"Kişisel kural eklendi: {metin}"
        if op == "gorev_ekle":
            memory.add_task(metin, ekstra, prio=dakika or 3)
            return f"Görev eklendi: {metin}"
        if op == "gorev_listele":
            ts = memory.get_tasks(include_done_today=True)
            return "\n".join(f"[{'✓' if t['done'] else ' '}] (P{t['priority']}) #{t['id']} {t['title']}" for t in ts) if ts else "Açık görev yok."
        if op == "gorev_tamamla":
            return memory.complete_task(metin)
        if op == "hatirlatici_kur":
            ts_target = parse_reminder_time(ekstra) if ekstra.strip() else None
            if ts_target is None:
                ts_target = time.time() + max(1, int(dakika or 10)) * 60
            rid = memory.add_reminder(metin, ts_target, ekstra if ekstra in ("daily", "weekly") else "none")
            return f"#{rid} hatırlatıcı {datetime.fromtimestamp(ts_target, TR_TZ).strftime('%d.%m %H:%M')} için kuruldu."
        if op == "hatirlatici_listele":
            rems = memory.get_pending_reminders()
            return "\n".join(f"#{r['id']} [{datetime.fromtimestamp(r['trigger_at'], TR_TZ).strftime('%d.%m %H:%M')}] {r['message']}" for r in rems) if rems else "Bekleyen hatırlatıcı yok."
        if op == "gecmis_ara":
            hits = memory.search_messages(metin)
            return "\n".join(f"[{h['title']}] {h['role']}: {h['text'][:120]}" for h in hits) if hits else "Eşleşen mesaj yok."
        if op == "hizli_not_ekle":
            return append_quick_note_line(metin)
        if op == "sohbet_disa_aktar":
            return f"Sohbet dışa aktarıldı: {memory.export_current_session()}"
        return _unknown("hafiza_ve_gorev", islem, valid)

    def pc_ve_sistem(islem: str, parametre: str = "", deger: int = 0) -> str:
        """PC ve sistem kontrolü. Geçerli islem değerleri:
        sahne, gece_modu, sistem_tani, self_test, yedek_geri_yukle, dosya_analiz,
        odak_ses, uygulama_ac, uygulama_kapat, medya, parlaklik, pano_oku,
        pano_cevir, pano_kod, sistem_durum, durum, test.
        """
        valid = (
            "sahne", "gece_modu", "sistem_tani", "self_test", "yedek_geri_yukle",
            "dosya_analiz", "odak_ses", "uygulama_ac", "uygulama_kapat", "medya",
            "parlaklik", "pano_oku", "pano_cevir", "pano_kod", "sistem_durum",
        )
        aliases = {
            "durum": "sistem_durum",
            "test": "sistem_tani",
            "listele": "sistem_durum",
            "health": "self_test",
        }
        raw_op = tr_lower((islem or "").strip())
        op = aliases.get(raw_op, raw_op)

        if op == "sahne":
            return run_scene(parametre, suite)
        if op == "gece_modu":
            return activate_night_mode()
        if op == "sistem_tani":
            return run_system_diagnostics()
        if op == "self_test":
            return run_self_test(memory)
        if op == "yedek_geri_yukle":
            return restore_latest_backup(parametre or "db", memory=memory)
        if op == "dosya_analiz":
            return analyze_local_file(parametre)
        if op == "odak_ses":
            return activate_background_audio(parametre)
        if op == "uygulama_ac" and ENABLE_PC_CONTROL and os.name == "nt":
            launch_app_item(parametre)
            return f"{parametre} açıldı."
        if op == "uygulama_kapat" and ENABLE_PC_CONTROL and os.name == "nt":
            return safe_kill_process(parametre)
        if op == "medya":
            return send_media_key(parametre)
        if op == "parlaklik":
            return set_brightness_win(int(deger or 60))
        if op in ("pano_oku", "pano_cevir", "pano_kod"):
            clip = read_os_clipboard()
            if not clip:
                return "Pano boş."
            if op == "pano_cevir":
                return ai_router.generate(f"Şu metni doğal Türkçeye çevir:\n{clip[:2500]}", fast=True)
            if op == "pano_kod":
                return ai_router.generate(f"Şu kod/hata çıktısındaki sorunu tespit et:\n{clip[:4000]}", timeout=18)
            return f"Pano içeriği: {clip[:1500]}"
        if op == "sistem_durum":
            return fetch_pc_system_stats()
        return _unknown("pc_ve_sistem", islem, valid)

    def spor_ve_hava(soru: str = "", sehir: str = "") -> str:
        """Spor (GS canlı maç / F1) ve hava durumu sorgularını ayırarak yanıtlar."""
        s_raw = (soru or "").strip()
        s = tr_lower(s_raw)
        if not s_raw and not sehir.strip():
            return "Kullanım: spor_ve_hava('maç takvimi') veya spor_ve_hava('hava durumu')"
        if s in ("durum", "listele", "test"):
            return "Kullanım: spor_ve_hava('maç takvimi') veya spor_ve_hava('hava durumu')"
        if any(k in s for k in ("f1", "formula", "yarış", "yaris")):
            try:
                from sports_live import fetch_f1_next_race
                r = fetch_f1_next_race()
                if r:
                    return f"Sıradaki F1: {r['competition']} — {r['type']} ({r['date']})"
            except Exception as exc:
                log_event(f"[SPORTS] F1 canlı sorgu hatası: {exc}")
            return suite.get_f1_next()
        if any(k in s for k in ("fikstür", "fikstur", "takvim", "program", "fixture")):
            return suite.get_gs_info("fixtures")
        if re.search(r"\b(maç|mac|gol|galatasaray|gs|skor|canlı|canli|live)\b", s):
            try:
                from sports_live import fetch_gs_live_match
                m = fetch_gs_live_match(force=True)
                if m:
                    return f"Canlı: {m['home']} {m['home_score']}-{m['away_score']} {m['away']} ({m['minute'] or m['status']})"
                return "Şu an canlı Galatasaray maçı bulunmuyor (API-Sports kontrol edildi)."
            except Exception as exc:
                return f"Spor verisi alınamadı: {exc}"
        if "hava" in s or "weather" in s:
            city_guess = sehir.strip()
            if not city_guess:
                cleaned = re.sub(r"\b(hava\s+durumu|hava|weather|nasıl|nasil|bugün|bugun|yarın|yarin)\b", "", s_raw, flags=re.I)
                city_guess = cleaned.strip(" ?,.")
            return _spor_ve_hava_orig("hava", city_guess)
        return _spor_ve_hava_orig(s_raw or "hava", sehir.strip())



    def _spor_ve_hava_orig(konu: str = "hava", sehir: str = "") -> str:
        """Hava durumu, Galatasaray ve F1 bilgileri. Geçerli konu değerleri:
        hava, sehir_ayarla, gs_mac_ozet, gs_fikstur, gs_canli, f1_yaris, spor_ozet.
        """
        valid = ("hava", "sehir_ayarla", "gs_mac_ozet", "gs_fikstur", "gs_canli", "f1_yaris", "spor_ozet")
        k = tr_lower((konu or "hava").strip())

        if k == "sehir_ayarla" and sehir.strip():
            set_state("default_city", sehir.strip())
            save_settings_atomic()
            return f"Varsayılan şehir '{sehir.strip()}' olarak kaydedildi."
        if k == "gs_mac_ozet":
            return suite.get_gs_matchday_summary()
        if k == "gs_fikstur":
            return suite.get_gs_info("fixtures")
        if k == "gs_canli":
            return suite.get_gs_info("live")
        if k == "f1_yaris":
            return suite.get_f1_next()
        if k == "spor_ozet":
            return f"{suite.get_gs_matchday_summary()} | {suite.get_f1_next()}"

        is_gs = any(w in k for w in ("galatasaray", "gs ", "gs_", "cimbom")) or k == "gs"
        if is_gs:
            if any(w in k for w in ("canlı", "canli", "skor", "live")):
                return suite.get_gs_info("live")
            if any(w in k for w in ("takvim", "fikstür", "fikstur", "fixture", "program")):
                return suite.get_gs_info("fixtures")
            return suite.get_gs_matchday_summary()
        if "f1" in k or "formula" in k or "yarış" in k or "yaris" in k:
            return suite.get_f1_next()
        if any(w in k for w in ("maç", "mac", "spor")):
            return f"{suite.get_gs_matchday_summary()} | {suite.get_f1_next()}"
        if k in ("", "hava", "hava_durumu", "hava durumu", "weather"):
            return suite.get_weather(sehir)

        return _unknown("spor_ve_hava", konu, valid)

    def araclar(islem: str, girdi: str = "") -> str:
        """Yardımcı araçlar. Geçerli islem değerleri:
        hesapla, link_ozet, rag_ara, kod_analiz, dil_kilidi, ses_sec,
        ses_profili, makro_kaydet, makro_calistir, kaynakli_web_ara,
        yanit_stili, listele, test.
        """
        valid = (
            "hesapla", "link_ozet", "rag_ara", "kod_analiz", "dil_kilidi", "ses_sec",
            "ses_profili", "makro_kaydet", "makro_calistir", "kaynakli_web_ara", "yanit_stili",
        )
        raw_op = tr_lower((islem or "").strip())
        if raw_op in ("listele", "durum"):
            return f"Kullanılabilir araçlar: {', '.join(valid)}"
        if raw_op == "test":
            return safe_eval_math("2+2")

        op = raw_op
        if op == "hesapla":
            return safe_eval_math(girdi)
        if op == "link_ozet":
            return summarize_web_url(girdi)
        if op == "rag_ara":
            return format_rag_results(memory, girdi)
        if op == "kod_analiz":
            return ai_router.generate(f"Şu kod/hata metnini analiz et ve düzeltilmiş halini ver:\n{girdi[:4500]}", timeout=18)
        if op == "dil_kilidi" and tr_lower(girdi.strip()) in LANG_LOCKS:
            set_state("lang_lock", tr_lower(girdi.strip()))
            save_settings_atomic()
            return f"Dil kilidi '{tr_lower(girdi.strip())}' yapıldı."
        if op == "ses_sec":
            return set_voice_by_name(girdi)
        if op == "ses_profili":
            return apply_voice_profile(girdi)
        if op == "makro_kaydet":
            parts = girdi.split(":", 1)
            return save_macro_from_spec(parts[0], parts[1]) if len(parts) == 2 else "Kullanım: adi:ileri:1.2,sag:0.5"
        if op == "makro_calistir":
            return run_saved_macro(girdi)
        if op == "kaynakli_web_ara":
            return run_sourced_web_search(girdi)
        if op == "yanit_stili":
            st_norm = tr_lower(girdi.strip())
            if st_norm in REPLY_STYLES:
                set_state("reply_style", st_norm)
                save_settings_atomic()
                return f"Yanıt biçimi '{st_norm}' olarak ayarlandı."
        return _unknown("araclar", islem, valid)

    def mcp_arac(
        islem: str = "listele",
        sunucu: str = "",
        arac: str = "",
        arguman_json: str = "{}",
    ) -> str:
        """Harici MCP (Model Context Protocol) sunucularındaki araçları listeler veya çalıştırır.
        Geçerli islem değerleri: listele, calistir.
        """
        op = tr_lower((islem or "listele").strip())
        if op in ("listele", "list", "durum", ""):
            tools = get_mcp_tools()
            if not tools:
                return "Aktif MCP aracı yok."
            return "Aktif MCP Araçları:\n" + "\n".join(
                f"- sunucu='{t['server']}' arac='{t['name']}': {t['description']}"
                for t in tools
            )
        if op in ("calistir", "call", "run"):
            if not sunucu.strip() or not arac.strip():
                return "Kullanım: sunucu ve arac adları gerekli (önce islem='listele' ile bakabilirsin)."
            args: Dict[str, Any] = {}
            raw_json = (arguman_json or "{}").strip()
            if raw_json:
                try:
                    parsed = json.loads(raw_json)
                    if isinstance(parsed, dict):
                        args = parsed
                except Exception as exc:
                    return f"Geçersiz arguman_json: {exc}"
            return call_mcp_tool(sunucu.strip(), arac.strip(), args)
        return _unknown("mcp_arac", islem, ("listele", "calistir"))

    _active_mcp = get_mcp_tools()
    if _active_mcp:
        _mcp_lines = "\n".join(
            f"- sunucu='{t['server']}' arac='{t['name']}': {t['description']}"
            for t in _active_mcp
        )
        mcp_arac.__doc__ = (mcp_arac.__doc__ or "") + f"\nŞu an yüklü araçlar:\n{_mcp_lines}"

    def haberler(kategori: str = "gundem", adet: int = 5) -> str:
        """Güncel Türkçe haber başlıklarını çeker (gundem, teknoloji, spor, ekonomi, bilim, dunya)."""
        return format_news_report(kategori, limit=adet)

    tools_list = [haberler, hafiza_ve_gorev, pc_ve_sistem, spor_ve_hava, araclar, ders_ve_sinav, net_kaydet, robot_kontrol, mcp_arac]
    tools_list.extend(get_plugin_tools())
    live_mgr.attach_tools(tools_list)
    return tools_list