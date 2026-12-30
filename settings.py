# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Merkezi Yapılandırma, Durum, Günlükleme, Ayar Kalıcılığı, QR, Matematik & Sistem Yardımcıları.

Güvenlik işlevleri (DPAPI, PIN hash/lockout, webhook lockout, oturum belirteçleri, maskeleme,
SSRF koruması ve yedek şifreleme) security.py modülünde toplanmıştır.
"""

import os
import sys
import re
import ast
import json
import time
import math
import glob
import ctypes
import socket
import shutil
import logging
import threading
import subprocess
import traceback
from collections import deque
from ctypes import wintypes
from datetime import datetime, timezone, timedelta
from logging.handlers import RotatingFileHandler
from typing import List, Optional, Tuple, Dict, Any

# Opsiyonel bağımlılık bayrakları
try:
    import pygame  # noqa: F401
    HAS_PYGAME = True
except ImportError:
    HAS_PYGAME = False

try:
    import pyaudio  # noqa: F401
    HAS_PYAUDIO = True
except ImportError:
    HAS_PYAUDIO = False

try:
    import websockets  # noqa: F401
    HAS_WEBSOCKETS = True
except ImportError:
    HAS_WEBSOCKETS = False

try:
    import edge_tts  # noqa: F401
    HAS_EDGE_TTS = True
except ImportError:
    HAS_EDGE_TTS = False

try:
    from pypdf import PdfReader, PdfWriter  # noqa: F401
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

try:
    from PIL import ImageGrab, Image, ImageDraw  # noqa: F401
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import pystray  # noqa: F401
    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False

try:
    import openwakeword  # type: ignore  # noqa: F401
    HAS_OPENWAKEWORD = True
except ImportError:
    HAS_OPENWAKEWORD = False


# =========================================================
# 0. YEREL .env YÜKLEYİCİ (HARİCİ BAĞIMLILIKSIZ)
# =========================================================
def _load_dotenv_file(path: str) -> None:
    """Yerel .env dosyasındaki değişkenleri os.environ'a yükler (mevcut ortam değişkenlerini ezmez)."""
    if not path or not os.path.isfile(path):
        return
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[7:].strip()
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                    val = val[1:-1]
                if key:
                    os.environ.setdefault(key, val)
    except Exception:
        pass


# =========================================================
# 1. KULLANICI YAPILANDIRMASI, YOLLAR & API ANAHTARLARI
# Güvenlik nedeniyle ham anahtarlar kaynak koda gömülmemiştir.
# Anahtarlar ortam değişkenlerinden, yerel .env dosyasından veya
# Windows'ta secrets.dpapi üzerinden okunur.
# =========================================================
# Frozen (.exe) modda kalıcı veriler exe'nin yanındaki klasörde, paket içi dosyalar _MEIPASS'te tutulur.
RESOURCE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
BASE_DIR = (
    os.path.dirname(os.path.abspath(sys.executable))
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
_load_dotenv_file(os.path.join(BASE_DIR, ".env"))
DATA_DIR = os.environ.get("JARVIS_DATA_DIR", BASE_DIR)
os.makedirs(DATA_DIR, exist_ok=True)
if os.path.normcase(os.path.abspath(DATA_DIR)) != os.path.normcase(os.path.abspath(BASE_DIR)):
    _load_dotenv_file(os.path.join(DATA_DIR, ".env"))

GEMINI_API_KEYS: List[str] = [
    k.strip() for k in os.environ.get("JARVIS_API_KEYS", "").split(",") if k.strip()
]

NEURO_ENDOCRINE_ENABLED: bool = False
NEURO_API_KEYS: List[str] = [
    k.strip() for k in os.environ.get("JARVIS_NEURO_KEYS", "").split(",") if k.strip()
]

GEMINI_MODELS: List[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
]
GEMINI_FAST_MODELS: List[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]
NEURO_MODEL: str = GEMINI_FAST_MODELS[0]
GEMINI_LIVE_MODELS: List[str] = [
    "models/gemini-2.5-flash-native-audio-preview-12-2025",
]

MODEL_TIMEOUT_SECONDS = 10
MODEL_BACKOFF_STEPS = (30, 120, 300)
KEY_COOLDOWN_SECONDS = 180

WS_HOST = "0.0.0.0"
WS_PORT = 8765
HTTP_PORT = 8766
OLED_UDP_PORT = 8769
WEB_PANEL_PIN = os.environ.get("JARVIS_WEB_PIN", "").strip()
WS_ALLOW_UNAUTH_LAN = os.environ.get("JARVIS_WS_ALLOW_UNAUTH_LAN", "0").strip() == "1"
WS_AUTH_TOKEN = os.environ.get("JARVIS_WS_TOKEN", "").strip()
WEBHOOK_TOKEN = os.environ.get("JARVIS_WEBHOOK_TOKEN", "").strip()

# API-Sports (Football & F1) — .env veya ortam değişkeninden okunur
API_SPORTS_KEY = os.environ.get("API_SPORTS_KEY", "").strip()
try:
    GS_TEAM_ID = int(os.environ.get("GS_TEAM_ID", "645").strip() or 645)
except ValueError:
    GS_TEAM_ID = 645

# Gemini Doğal TTS
GEMINI_TTS_ENABLED = os.environ.get("GEMINI_TTS_ENABLED", "1").strip() == "1"
GEMINI_TTS_MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts").strip()
GEMINI_TTS_VOICE = os.environ.get("GEMINI_TTS_VOICE", "Aoede").strip()  # Aoede, Kore, Puck, Charon, Fenrir

ASSISTANT_NAME = "Jarvis"
APP_VERSION = "v35.10"
from profile_config import PROFILE as _PROFILE
DEFAULT_CITY = str(_PROFILE.get("default_city", "Istanbul"))
YKS_TARGET_DATE = str(_PROFILE.get("exam_target_date", "2027-06-19 10:15"))
WEEKLY_STUDY_TARGET_MIN = 2400
DEFAULT_MONTHLY_BUDGET_TL = 5000.0

VOICE_TR = "tr-TR-AhmetNeural"
VOICE_EN = "en-US-AndrewNeural"
VOICE_OPTIONS_TR = {"Ahmet": "tr-TR-AhmetNeural", "Emel": "tr-TR-EmelNeural"}
VOICE_OPTIONS_EN = {
    "Andrew": "en-US-AndrewNeural",
    "Ava": "en-US-AvaNeural",
    "Ryan": "en-GB-RyanNeural",
    "Sonia": "en-GB-SoniaNeural",
}

VOICE_PROFILES: Dict[str, Dict[str, Any]] = {
    "akici": {"rate_boost": 20, "pitch": "+0Hz", "style": "dengeli"},
    "sakin": {"rate_boost": -5, "pitch": "-4Hz", "style": "dengeli"},
    "canli": {"rate_boost": 30, "pitch": "+5Hz", "style": "kisa"},
    "gece": {"rate_boost": -10, "pitch": "-6Hz", "style": "kisa"},
}

DEFAULT_MACROS: Dict[str, List[Tuple[str, float]]] = {
    "selam": [("left", 0.3), ("right", 0.6), ("left", 0.3)],
    "kare": [
        ("forward", 1.0), ("right", 0.55),
        ("forward", 1.0), ("right", 0.55),
        ("forward", 1.0), ("right", 0.55),
        ("forward", 1.0), ("right", 0.55),
    ],
}

APP_GROUPS: Dict[str, List[str]] = {
    "akşam_keyfi": ["spotify", "discord"],
    "oyun_zamani": ["steam", "discord"],
}

SCENES: Dict[str, Dict[str, Any]] = {
    "calisma": {
        "label": "Çalışma Sahnesi",
        "desc": "Discord/Steam kapatır, Alpha binaural + 50 dk Pomodoro + kısa yanıt açar.",
        "close_apps": ["Discord.exe", "steam.exe"],
        "binaural": "alpha",
        "ambient": "yagmur",
        "theme": "camgobegi",
        "style": "kisa",
        "pomo_min": 50,
    },
    "mac": {
        "label": "Maç Sahnesi",
        "desc": "GS sarı-kırmızı tema, canlı profil ve maç özeti.",
        "theme": "amber",
        "profile": "canli",
        "gs_matchday": True,
        "ambient": "kapali",
        "binaural": "kapat",
    },
    "film": {
        "label": "Film Sahnesi",
        "desc": "Sessiz mod, spoiler koruma ve düşük parlaklık (%30).",
        "silent": True,
        "spoiler": True,
        "brightness": 30,
        "theme": "mor",
        "ambient": "kapali",
        "binaural": "kapat",
    },
    "uyku": {
        "label": "Uyku Sahnesi",
        "desc": "Gece profili, amber tema, düşük parlaklık ve yarın özeti.",
        "profile": "gece",
        "theme": "amber",
        "brightness": 20,
        "ambient": "beyaz",
        "binaural": "theta",
    },
}

_WINDOWS_PROTECTED_PROCS = {
    "explorer.exe", "winlogon.exe", "csrss.exe", "lsass.exe",
    "services.exe", "smss.exe", "svchost.exe", "system", "dwm.exe",
    "wininit.exe", "fontdrvhost.exe",
}

CUSTOM_GREETING = ""
CUSTOM_GOODBYE = "Tamam, görüşürüz. Hazır olduğumda buradayım."

ENABLE_OLED = True
ENABLE_OLED_SUBPROCESS = True
ENABLE_TKINTER_BAR = True
ENABLE_PC_CONTROL = True
ENABLE_STARTUP_BRIEFING = True
ENABLE_BATTERY_ALERTS = True
ENABLE_TRAY_MODE = True
ENABLE_DOWNLOADS_WATCHER = True
ENABLE_WINDOW_MONITOR = True
ENABLE_AUTO_SPORTS_ALERTS = True
ALWAYS_ON_TOP_DEFAULT = True
# False: CMD penceresinde canlı loglar görünür ve WinError 6 hatası önlenir.
HIDE_CONSOLE = False
EYE_BLINK_SPEED = 1.0
EYE_LOOK_SPEED = 0.20
LIVE_AUTO_SLEEP_SECONDS = 300

# Tüm veri/log/ayar yolları çalışma dizininden (CWD) bağımsız olarak BASE_DIR / DATA_DIR'e sabitlenir.
DB_FILE = os.path.join(DATA_DIR, "robot_memory.db")
BACKUP_DIR = os.path.join(BASE_DIR, "yedekler")
NOTES_DIR = os.path.join(BASE_DIR, "ders_notlari")
SCREENSHOTS_DIR = os.path.join(BASE_DIR, "ekran_goruntuleri")
EXPORTS_DIR = os.path.join(BASE_DIR, "sohbet_ciktilari")
UPLOADS_DIR = os.path.join(BASE_DIR, "gelen_dosyalar")
LOGS_DIR = os.path.join(BASE_DIR, "gunlukler")
PLUGINS_DIR = os.path.join(BASE_DIR, "plugins")
QUICK_NOTES_FILE = os.path.join(BASE_DIR, "notlarim.md")
AUDIO_DIR = os.path.join(BASE_DIR, "voice_cache")
SETTINGS_FILE = os.path.join(DATA_DIR, "robot_settings.json")
GS_CACHE_FILE = os.path.join(BASE_DIR, "gs_fixtures.json")
SECRETS_DPAPI_FILE = os.path.join(DATA_DIR, "secrets.dpapi")
ERROR_LOG_FILE = os.path.join(DATA_DIR, "robot_error.log")
APP_LOG_FILE = os.path.join(LOGS_DIR, "jarvis.log")
AUTH_STATE_FILE = os.path.join(DATA_DIR, "auth_state.json")

TR_TZ = timezone(timedelta(hours=3))
VALID_MOVE_COMMANDS = {"forward", "backward", "left", "right", "roam", "stop"}

EYE_THEMES = {
    "camgobegi": (0, 235, 255),
    "mor": (185, 95, 255),
    "amber": (255, 190, 45),
    "neon_yesil": (50, 255, 130),
    "pembe": (255, 105, 195),
}
EYE_SHAPES = ("kare", "yuvarlak", "kedi", "piksel", "anime")
EYE_MOODS = ("normal", "mutlu", "dusunen", "uyuyan", "uyarili")
_EYE_MOOD_ALIASES = {
    "happy": "mutlu",
    "excited": "mutlu",
    "sleepy": "uyuyan",
    "sleep": "uyuyan",
    "surprised": "uyarili",
    "alert": "uyarili",
    "warn": "uyarili",
    "thinking": "dusunen",
    "idle": "normal",
}


def normalize_eye_mood(mood: str) -> str:
    """İngilizce/alias göz ifadelerini EYE_MOODS içindeki kanonik Türkçe değerlere çevirir."""
    m = tr_lower(str(mood or "normal").strip())
    m = _EYE_MOOD_ALIASES.get(m, m)
    return m if m in EYE_MOODS else "normal"
REPLY_STYLES = ("dengeli", "kisa", "detayli", "maddeli")
LANG_LOCKS = ("oto", "tr", "en")

CUSTOM_PERSONAS: Dict[str, str] = {
    "jarvis": "Sinematik J.A.R.V.I.S. Komuta Modundasın: Ağırbaşlı, net, soğukkanlı ve yerinde kuru esprili konuş.",
    "koç": "Disiplinli, motive edici ve doğrudan hedefe odaklı bir koç gibi konuş.",
    "rahat": "Esprili, doğal ve samimi bir dost gibi konuş.",
    "odak": "Çok kısa, dikkat dağıtmayan ve net yanıtlar ver.",
}

FORBIDDEN_PHRASES = (
    "harika bir soru!",
    "harika soru!",
    "elbette, memnuniyetle!",
    "tabii ki, yardımcı olmaktan mutluluk duyarım",
)

HOLIDAYS_TR = [
    ("2027-01-01", "Yılbaşı"),
    ("2027-03-09", "Ramazan Bayramı Arifesi"),
    ("2027-03-10", "Ramazan Bayramı 1. Gün"),
    ("2027-04-23", "Ulusal Egemenlik ve Çocuk Bayramı"),
    ("2027-05-01", "Emek ve Dayanışma Günü"),
    ("2027-05-16", "Kurban Bayramı Arifesi"),
    ("2027-05-17", "Kurban Bayramı 1. Gün"),
    ("2027-05-19", "Atatürk'ü Anma, Gençlik ve Spor Bayramı"),
    ("2027-07-15", "Demokrasi ve Milli Birlik Günü"),
    ("2027-08-30", "Zafer Bayramı"),
    ("2027-10-28", "Cumhuriyet Bayramı Arifesi"),
    ("2027-10-29", "Cumhuriyet Bayramı"),
]

# Ollama & El Takibi
OLLAMA_ENABLED = os.environ.get("JARVIS_OLLAMA_ENABLED", "1").strip() == "1"
OLLAMA_SMART_ROUTE = os.environ.get("JARVIS_OLLAMA_SMART_ROUTE", "1").strip() == "1"
OLLAMA_BASE_URL = os.environ.get("JARVIS_OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_FALLBACK_MODEL = os.environ.get("JARVIS_OLLAMA_MODEL", "gemma3:4b").strip()
OLLAMA_TIMEOUT_SEC = int(os.environ.get("JARVIS_OLLAMA_TIMEOUT_SEC", "25"))
OLLAMA_KEEP_ALIVE = os.environ.get("JARVIS_OLLAMA_KEEP_ALIVE", "0").strip()
OLLAMA_TEMPERATURE = float(os.environ.get("JARVIS_OLLAMA_TEMPERATURE", "0.3"))
HAND_TRACKING_ENABLED: bool = False
HAND_SCROLL_SENSITIVITY: int = 900
HAND_FPS_LIMIT: int = 12

for _d in (BACKUP_DIR, NOTES_DIR, AUDIO_DIR, SCREENSHOTS_DIR, EXPORTS_DIR, UPLOADS_DIR, LOGS_DIR, PLUGINS_DIR):
    os.makedirs(_d, exist_ok=True)


def win_creation_flags() -> int:
    """Windows alt süreçlerinde boş CMD penceresi açılmasını önler."""
    if os.name == "nt":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return 0


# =========================================================
# 2. GÜVENLİ STDOUT/STDERR, ROTATING LOGGING & HATA KANCA SİSTEMİ
# =========================================================
_devnull_fh = None


def _ensure_safe_std_streams():
    """pythonw.exe veya FreeConsole sonrası WinError 6 çökmesini önlemek için geçersiz stdout/stderr'i yönlendirir."""
    global _devnull_fh
    for attr in ("stdout", "stderr"):
        stream = getattr(sys, attr, None)
        needs_fix = stream is None
        if not needs_fix:
            try:
                stream.fileno()
            except Exception:
                needs_fix = True
        if needs_fix:
            if _devnull_fh is None:
                _devnull_fh = open(os.devnull, "w", encoding="utf-8", errors="replace")
            setattr(sys, attr, _devnull_fh)
        elif hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_ensure_safe_std_streams()

_log_ring = deque(maxlen=120)
_log_ring_lock = threading.Lock()
_console_handler = None


class _RingBufferHandler(logging.Handler):
    def emit(self, record):
        try:
            msg = self.format(record)
            with _log_ring_lock:
                _log_ring.append(msg)
        except Exception:
            pass


logger = logging.getLogger("jarvis")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _fmt = logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s", "%H:%M:%S")
    try:
        _fh = RotatingFileHandler(APP_LOG_FILE, maxBytes=3 * 1024 * 1024, backupCount=3, encoding="utf-8")
        _fh.setFormatter(_fmt)
        logger.addHandler(_fh)
    except Exception:
        pass
    _rh = _RingBufferHandler()
    _rh.setFormatter(_fmt)
    logger.addHandler(_rh)
    # Gerçek bir konsol varsa (pythonw değilse) CMD'ye de anlık yaz
    if sys.stdout is not None and getattr(sys.stdout, "name", "") != os.devnull:
        try:
            _console_handler = logging.StreamHandler(sys.stdout)
            _console_handler.setFormatter(_fmt)
            logger.addHandler(_console_handler)
        except Exception:
            _console_handler = None


def get_recent_logs(limit: int = 30) -> List[str]:
    with _log_ring_lock:
        items = list(_log_ring)
    return items[-max(1, limit):]


def hide_console_if_enabled(force: bool = False):
    """Konsolu gizlemeden önce stdout/stderr'i güvenli şekilde devnull'a bağlar (WinError 6 önlenir)."""
    global _devnull_fh, _console_handler
    if not (force or HIDE_CONSOLE) or os.name != "nt":
        return
    try:
        if _console_handler is not None:
            logger.removeHandler(_console_handler)
            _console_handler = None
        if _devnull_fh is None:
            _devnull_fh = open(os.devnull, "w", encoding="utf-8", errors="replace")
        sys.stdout = _devnull_fh
        sys.stderr = _devnull_fh
        ctypes.windll.kernel32.FreeConsole()
    except Exception:
        pass


def _rotate_error_log_if_needed(max_bytes: int = 5 * 1024 * 1024):
    try:
        if os.path.exists(ERROR_LOG_FILE) and os.path.getsize(ERROR_LOG_FILE) > max_bytes:
            old_p = ERROR_LOG_FILE + ".old"
            if os.path.exists(old_p):
                os.remove(old_p)
            os.replace(ERROR_LOG_FILE, old_p)
    except Exception:
        pass


def _log_uncaught_exception(exc_type, exc_value, exc_tb, context: str = "main"):
    try:
        _rotate_error_log_if_needed()
        ts = datetime.now(TR_TZ).strftime("%Y-%m-%d %H:%M:%S")
        tb_txt = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        with open(ERROR_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n[{ts}] ({context}) Beklenmeyen Hata:\n{tb_txt}\n")
        logger.error("(%s) %s: %s", context, exc_type.__name__, exc_value)
    except Exception:
        pass


def install_error_hooks():
    def _sys_hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        _log_uncaught_exception(exc_type, exc_value, exc_tb, "main")

    def _thread_hook(args):
        _log_uncaught_exception(
            args.exc_type, args.exc_value, args.exc_traceback,
            f"thread:{getattr(args.thread, 'name', 'unknown')}"
        )

    sys.excepthook = _sys_hook
    if hasattr(threading, "excepthook"):
        threading.excepthook = _thread_hook


# =========================================================
# 3. MERKEZİ DURUM, SSE & ATOMİK AYAR YÖNETİMİ
# =========================================================
state_lock = threading.RLock()
reminder_wakeup_event = threading.Event()
_mutex_handle = None
_sse_lock = threading.Lock()
_sse_clients: List[Dict[str, Any]] = []
start_ts = time.time()
msg_count = 0
tool_count = 0
body_lock_active = False
spoiler_protection = False
dnd_active = False
command_stats: Dict[str, int] = {}
custom_aliases: Dict[str, str] = {}
clip_history: List[str] = []
clip_lock = threading.Lock()
undo_stack: List[Dict[str, Any]] = []
undo_lock = threading.Lock()
scratchpad_items: List[str] = []
scratchpad_lock = threading.Lock()
api_key_stats: Dict[str, Dict[str, int]] = {}
api_stats_lock = threading.Lock()
pending_confirmation_lock = threading.Lock()
pending_confirmation: Optional[Dict[str, Any]] = None

telemetry_lock = threading.RLock()
telemetry_data: Dict[str, Any] = {
    "battery_v": 0.0,
    "battery_pct": 100,
    "wifi_rssi": -55,
    "distance_cm": 999,
    "light_lux": 300,
    "head_yaw": 0,
    "head_pitch": 0,
    "body_connected": False,
    "binaural_mode": "kapali",
    "ambient_sound": "kapali",
    "persona_override": "",
}

app_state: Dict[str, Any] = {
    "running": True,
    "comm_mode": "text_voice",
    "voice_enabled": True,
    "silent_mode": False,
    "voice_tr": VOICE_TR,
    "voice_en": VOICE_EN,
    "voice_profile": "akici",
    "voice_pitch": "+0Hz",
    "lang_lock": "oto",
    "saved_macros": {k: list(v) for k, v in DEFAULT_MACROS.items()},
    "is_speaking": False,
    "last_speak_end": 0.0,
    "interrupt_speech": False,
    "live_active": False,
    "live_muted": False,
    "live_last_audio_ts": 0.0,
    "live_sleep_sec": LIVE_AUTO_SLEEP_SECONDS,
    "last_reply": "",
    "last_spoken_text": "",
    "speech_rate_boost": 20,
    "reply_style": "dengeli",
    "weekly_target_min": WEEKLY_STUDY_TARGET_MIN,
    "monthly_budget_tl": DEFAULT_MONTHLY_BUDGET_TL,
    "yks_target_date": YKS_TARGET_DATE,
    "battery_alerts": ENABLE_BATTERY_ALERTS,
    "privacy_mode": False,
    "monologue_mode": False,
    "monologue_buffer": [],
    "monologue_start": 0.0,
    "flashcard_mode": False,
    "flashcard_topic": "",
    "flashcard_correct": 0,
    "flashcard_wrong": 0,
    "pending_quiz_request": "",
    "eye_theme": "camgobegi",
    "eye_shape": "kare",
    "eye_mood": "normal",
    "oled_pos": None,
    "weather_effect": "none",
    "mini_widget": False,
    "always_on_top": ALWAYS_ON_TOP_DEFAULT,
    "audio_level": 0.0,
    "ui_busy": False,
    "active_model": GEMINI_MODELS[0],
    "last_latency_sec": 0.0,
    "esp32_connected": False,
    "esp32_ping_ms": -1,
    "robot_speed": 70,
    "last_move_cmd": "STOP",
    "last_move_time": 0.0,
    "move_history": [],
    "default_city": DEFAULT_CITY,
    "last_weather_summary": "",
    "gs_matchday": False,
    "session_seq": 0,
    "neuro_enabled": NEURO_ENDOCRINE_ENABLED,
    "hand_tracking_enabled": False,
    "oled_eyes_enabled": True,
    "focus_window_req": 0,
    "spotlight_req": 0,
    "last_user_activity_ts": time.time(),
    "live_mic_threshold": 700,
    "pomo_progress": 0.0,
    "active_window_name": "",
    "wakeword_enabled": False,
    "reflection_hour": 22,
    "backup_cloud_dir": "",
    "logs": [],
    "ui_alerts": [],
}


def broadcast_sse(ev_type: str = "state"):
    seq = int(get_state("session_seq") or 0)
    with _sse_lock:
        alive = []
        for c in _sse_clients:
            try:
                c["event"] = ev_type
                c["seq"] = seq
                c["cond"].set()
                alive.append(c)
            except Exception:
                pass
        _sse_clients[:] = alive


def get_state(key: str) -> Any:
    with state_lock:
        return app_state.get(key)


def set_state(key: str, val: Any):
    with state_lock:
        app_state[key] = val
    if key in (
        "comm_mode", "silent_mode", "voice_profile", "eye_mood",
        "eye_theme", "eye_shape", "session_seq", "active_model",
        "pomo_progress", "live_active",
    ):
        try:
            broadcast_sse(key)
        except Exception:
            pass


def push_ui_alert(msg: str, level: str = "info"):
    if dnd_active:
        logger.info("[DND susturdu] %s", msg)
        return
    with state_lock:
        app_state["ui_alerts"].append(msg)
    lvl = str(level or "info").lower()
    if lvl in ("warn", "warning"):
        logger.warning("Uyarı: %s", msg)
    elif lvl in ("err", "error"):
        logger.error("Uyarı: %s", msg)
    else:
        logger.info("Uyarı: %s", msg)


def pop_ui_alerts() -> List[str]:
    with state_lock:
        items = list(app_state["ui_alerts"])
        app_state["ui_alerts"].clear()
    return items


def log_event(msg: str):
    ts = datetime.now(TR_TZ).strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    with state_lock:
        logs = app_state["logs"]
        logs.append(line)
        if len(logs) > 80:
            del logs[:-80]
    logger.info("%s", msg)


def tr_lower(text: str) -> str:
    return (text or "").replace("İ", "i").replace("I", "ı").lower()


def detect_session_group(title_or_text: str) -> str:
    t = tr_lower(title_or_text)
    if any(k in t for k in ("pc", "spotify", "parlaklık", "pano", "ekran", "pencere", "yedek", "ses", "odak", "kod")):
        return "PC / Sistem"
    if any(k in t for k in ("galatasaray", "gs", "f1", "formula", "hava", "izleme", "dizi")):
        return "Medya / Spor"
    if any(k in t for k in ("yks", "tyt", "ayt", "net", "soru", "pomo", "ders", "flashcard", "plan")):
        return "Çalışma / Not"
    return "Genel"


# =========================================================
# 4. SINGLE INSTANCE, AUTOSTART & AYAR YÖNETİMİ
# =========================================================
def acquire_single_instance_mutex(focus_cb=None) -> bool:
    global _mutex_handle
    if os.name != "nt":
        return True
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        user32.FindWindowW.restype = wintypes.HWND
        user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.SetForegroundWindow.argtypes = [wintypes.HWND]

        ERROR_ALREADY_EXISTS = 183
        h = kernel32.CreateMutexW(None, False, "Local\\JarvisRobotCoreV35Mutex")
        last_err = ctypes.get_last_error()
        if not h:
            return True
        _mutex_handle = h
        if last_err == ERROR_ALREADY_EXISTS:
            title = f"{ASSISTANT_NAME} Kontrol Merkezi {APP_VERSION} (Ctrl+Shift+J | Alt+Space | Ctrl+F)"
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                user32.ShowWindow(hwnd, 9)
                user32.SetForegroundWindow(hwnd)
            if callable(focus_cb):
                focus_cb()
            return False
        return True
    except Exception:
        return True


def release_single_instance_mutex():
    global _mutex_handle
    if os.name == "nt" and _mutex_handle:
        try:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel32.CloseHandle.restype = wintypes.BOOL
            kernel32.CloseHandle(wintypes.HANDLE(_mutex_handle))
        except Exception:
            pass
        _mutex_handle = None


def get_windows_autostart_status() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, "JarvisRobotCore")
            return True
    except Exception:
        return False


def set_windows_autostart(enabled: bool) -> str:
    if os.name != "nt":
        return "Otomatik başlatma yalnızca Windows'ta desteklenir."
    try:
        import winreg
        reg_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                py_exe = sys.executable
                pyw_exe = py_exe.replace("python.exe", "pythonw.exe")
                runner = pyw_exe if os.path.exists(pyw_exe) else py_exe
                main_script = os.path.join(BASE_DIR, "main.py")
                cmd_val = f'"{runner}" "{main_script}" --tray'
                winreg.SetValueEx(key, "JarvisRobotCore", 0, winreg.REG_SZ, cmd_val)
                return "Windows otomatik başlatma AÇILDI (sistem tepsisinde sessiz başlar)."
            try:
                winreg.DeleteValue(key, "JarvisRobotCore")
            except FileNotFoundError:
                pass
            return "Windows otomatik başlatma KAPATILDI."
    except Exception as e:
        return f"Otomatik başlatma ayarlanamadı: {e}"


_debounce_lock = threading.Lock()
_debounce_timer: Optional[threading.Timer] = None


def _write_settings_now():
    raw_macros = get_state("saved_macros") or {}
    ser_macros = {k: [[act, float(dur)] for act, dur in v] for k, v in raw_macros.items()}
    cm = get_state("comm_mode")
    # Kapanırken geçici 'live' yerine güvenli mod kaydet
    if cm == "live":
        cm = "text_voice"
    data = {
        "eye_theme": get_state("eye_theme"),
        "eye_shape": get_state("eye_shape"),
        "eye_mood": get_state("eye_mood"),
        "oled_pos": get_state("oled_pos"),
        "oled_eyes_enabled": bool(get_state("oled_eyes_enabled")),
        "always_on_top": bool(get_state("always_on_top")),
        "battery_alerts": bool(get_state("battery_alerts")),
        "robot_speed": get_state("robot_speed"),
        "speech_rate_boost": get_state("speech_rate_boost"),
        "voice_tr": get_state("voice_tr"),
        "voice_en": get_state("voice_en"),
        "voice_profile": get_state("voice_profile"),
        "voice_pitch": get_state("voice_pitch"),
        "lang_lock": get_state("lang_lock"),
        "saved_macros": ser_macros,
        "reply_style": get_state("reply_style"),
        "default_city": get_state("default_city"),
        "weekly_target_min": get_state("weekly_target_min"),
        "monthly_budget_tl": get_state("monthly_budget_tl"),
        "yks_target_date": get_state("yks_target_date"),
        "live_sleep_sec": get_state("live_sleep_sec"),
        "comm_mode": cm,
        "silent_mode": bool(get_state("silent_mode")),
        "neuro_enabled": bool(get_state("neuro_enabled")),
        "hand_tracking_enabled": bool(get_state("hand_tracking_enabled")),
        "backup_cloud_dir": str(get_state("backup_cloud_dir") or ""),
        "reflection_hour": int(get_state("reflection_hour") or 22),
    }
    tmp = SETTINGS_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, SETTINGS_FILE)
    except Exception as e:
        log_event(f"Ayar kayıt hatası: {e}")


def flush_settings_now():
    global _debounce_timer
    with _debounce_lock:
        if _debounce_timer is not None:
            _debounce_timer.cancel()
            _debounce_timer = None
    _write_settings_now()


def save_settings_atomic(immediate: bool = False):
    global _debounce_timer
    if immediate:
        flush_settings_now()
        return
    with _debounce_lock:
        if _debounce_timer is not None:
            _debounce_timer.cancel()
        _debounce_timer = threading.Timer(1.5, _write_settings_now)
        _debounce_timer.daemon = True
        _debounce_timer.start()


def get_editable_settings() -> Dict[str, Any]:
    return {
        "voice_tr": get_state("voice_tr") or VOICE_TR,
        "voice_en": get_state("voice_en") or VOICE_EN,
        "voice_profile": get_state("voice_profile") or "akici",
        "speech_rate_boost": int(get_state("speech_rate_boost") if get_state("speech_rate_boost") is not None else 20),
        "voice_pitch": str(get_state("voice_pitch") or "+0Hz"),
        "lang_lock": get_state("lang_lock") or "oto",
        "silent_mode": bool(get_state("silent_mode")),
        "reply_style": get_state("reply_style") or "dengeli",
        "default_city": str(get_state("default_city") or DEFAULT_CITY),
        "weekly_target_min": int(get_state("weekly_target_min") or WEEKLY_STUDY_TARGET_MIN),
        "monthly_budget_tl": float(get_state("monthly_budget_tl") or DEFAULT_MONTHLY_BUDGET_TL),
        "yks_target_date": str(get_state("yks_target_date") or YKS_TARGET_DATE),
        "live_sleep_sec": int(get_state("live_sleep_sec") or LIVE_AUTO_SLEEP_SECONDS),
        "eye_theme": get_state("eye_theme") or "camgobegi",
        "eye_shape": get_state("eye_shape") or "kare",
        "eye_mood": get_state("eye_mood") or "normal",
        "oled_eyes_enabled": bool(get_state("oled_eyes_enabled")),
        "always_on_top": bool(get_state("always_on_top")),
        "battery_alerts": bool(get_state("battery_alerts")),
        "neuro_enabled": bool(get_state("neuro_enabled")),
        "hand_tracking_enabled": bool(get_state("hand_tracking_enabled")),
        "backup_cloud_dir": str(get_state("backup_cloud_dir") or ""),
        "reflection_hour": int(get_state("reflection_hour") or 22),
    }


def apply_editable_settings(payload: Dict[str, Any], reset_defaults: bool = False) -> Dict[str, Any]:
    if reset_defaults:
        defaults = {
            "voice_tr": VOICE_TR, "voice_en": VOICE_EN, "voice_profile": "akici",
            "speech_rate_boost": 20, "voice_pitch": "+0Hz", "lang_lock": "oto",
            "silent_mode": False, "reply_style": "dengeli", "default_city": DEFAULT_CITY,
            "weekly_target_min": WEEKLY_STUDY_TARGET_MIN, "monthly_budget_tl": DEFAULT_MONTHLY_BUDGET_TL,
            "yks_target_date": YKS_TARGET_DATE, "live_sleep_sec": LIVE_AUTO_SLEEP_SECONDS,
            "eye_theme": "camgobegi", "eye_shape": "kare", "eye_mood": "normal",
            "oled_eyes_enabled": True, "always_on_top": ALWAYS_ON_TOP_DEFAULT,
            "battery_alerts": ENABLE_BATTERY_ALERTS, "neuro_enabled": NEURO_ENDOCRINE_ENABLED,
            "hand_tracking_enabled": False, "backup_cloud_dir": "", "reflection_hour": 22,
        }
        for k, v in defaults.items():
            set_state(k, v)
        set_state("voice_enabled", get_state("comm_mode") == "text_voice" and not bool(get_state("silent_mode")))
        save_settings_atomic()
        return get_editable_settings()

    d = payload or {}
    if d.get("voice_tr") in set(VOICE_OPTIONS_TR.values()):
        set_state("voice_tr", d["voice_tr"])
    if d.get("voice_en") in set(VOICE_OPTIONS_EN.values()):
        set_state("voice_en", d["voice_en"])
    prof_key = tr_lower(str(d.get("voice_profile") or ""))
    if prof_key in VOICE_PROFILES:
        set_state("voice_profile", prof_key)
    if "speech_rate_boost" in d:
        try:
            set_state("speech_rate_boost", max(-25, min(45, int(d["speech_rate_boost"]))))
        except (TypeError, ValueError):
            pass
    if "voice_pitch" in d:
        p_raw = str(d["voice_pitch"]).strip()
        if re.fullmatch(r"[+-]?\d+Hz", p_raw, flags=re.I):
            set_state("voice_pitch", p_raw if p_raw.startswith(("+", "-")) else f"+{p_raw}")
    lk = tr_lower(str(d.get("lang_lock") or ""))
    if lk in LANG_LOCKS:
        set_state("lang_lock", lk)
    if "silent_mode" in d:
        sm = bool(d["silent_mode"])
        set_state("silent_mode", sm)
        set_state("voice_enabled", get_state("comm_mode") == "text_voice" and not sm)
    st_val = tr_lower(str(d.get("reply_style") or ""))
    if st_val in REPLY_STYLES:
        set_state("reply_style", st_val)
    if "default_city" in d:
        c_clean = str(d["default_city"]).strip()[:60]
        if c_clean:
            set_state("default_city", c_clean)
    if "weekly_target_min" in d:
        try:
            set_state("weekly_target_min", max(60, min(10080, int(d["weekly_target_min"]))))
        except (TypeError, ValueError):
            pass
    if "monthly_budget_tl" in d:
        try:
            set_state("monthly_budget_tl", max(100.0, min(1_000_000.0, float(d["monthly_budget_tl"]))))
        except (TypeError, ValueError):
            pass
    if "yks_target_date" in d:
        dt_str = str(d["yks_target_date"]).strip()
        try:
            datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
            set_state("yks_target_date", dt_str)
        except ValueError:
            pass
    if "live_sleep_sec" in d:
        try:
            set_state("live_sleep_sec", max(30, min(3600, int(d["live_sleep_sec"]))))
        except (TypeError, ValueError):
            pass
    th_val = tr_lower(str(d.get("eye_theme") or ""))
    if th_val in EYE_THEMES:
        set_state("eye_theme", th_val)
    sh_val = tr_lower(str(d.get("eye_shape") or ""))
    if sh_val in EYE_SHAPES:
        set_state("eye_shape", sh_val)
    md_val = tr_lower(str(d.get("eye_mood") or ""))
    if md_val in EYE_MOODS:
        set_state("eye_mood", md_val)
    if "always_on_top" in d:
        set_state("always_on_top", bool(d["always_on_top"]))
    if "battery_alerts" in d:
        set_state("battery_alerts", bool(d["battery_alerts"]))
    if "neuro_enabled" in d:
        set_state("neuro_enabled", bool(d["neuro_enabled"]))
    if "hand_tracking_enabled" in d:
        set_state("hand_tracking_enabled", bool(d["hand_tracking_enabled"]))
    if "backup_cloud_dir" in d:
        set_state("backup_cloud_dir", str(d["backup_cloud_dir"]).strip()[:240])
    if "oled_eyes_enabled" in d:
        set_state("oled_eyes_enabled", bool(d["oled_eyes_enabled"]))
    if "reflection_hour" in d:
        try:
            set_state("reflection_hour", max(0, min(23, int(d["reflection_hour"]))))
        except (TypeError, ValueError):
            pass
    save_settings_atomic()
    return get_editable_settings()


def load_settings():
    if not os.path.exists(SETTINGS_FILE):
        return
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        for k in (
            "eye_theme", "eye_shape", "eye_mood", "oled_pos", "oled_eyes_enabled",
            "always_on_top", "battery_alerts", "robot_speed", "speech_rate_boost",
            "voice_tr", "voice_en", "voice_profile", "voice_pitch", "lang_lock",
            "reply_style", "default_city", "weekly_target_min", "monthly_budget_tl",
            "yks_target_date", "live_sleep_sec", "comm_mode", "silent_mode",
            "neuro_enabled", "hand_tracking_enabled", "backup_cloud_dir",
            "reflection_hour",
        ):
            if k in d:
                set_state(k, d[k])
        if isinstance(d.get("saved_macros"), dict):
            merged = {k: list(v) for k, v in DEFAULT_MACROS.items()}
            for mk, steps in d["saved_macros"].items():
                if isinstance(steps, list):
                    merged[str(mk)] = [
                        (str(s[0]), float(s[1]))
                        for s in steps
                        if isinstance(s, (list, tuple)) and len(s) >= 2
                    ]
            set_state("saved_macros", merged)
        set_state("voice_enabled", get_state("comm_mode") == "text_voice" and not bool(get_state("silent_mode")))
    except Exception as e:
        log_event(f"Ayar yükleme hatası: {e}")


# =========================================================
# 5. QR KOD, TTS METİN BİÇİMLEME, HESAPLAYICI & PANO YARDIMCILARI
# =========================================================
def _qr_gf_init():
    exp = [0] * 512
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


_QR_EXP, _QR_LOG = _qr_gf_init()


def _qr_gf_mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _QR_EXP[_QR_LOG[a] + _QR_LOG[b]]


def _qr_rs_encode(data: List[int], ec_len: int) -> List[int]:
    poly = [1]
    for i in range(ec_len):
        nxt = [0] * (len(poly) + 1)
        g = _QR_EXP[i]
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _qr_gf_mul(c, g)
        poly = nxt
    rem = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = rem[i]
        if coef != 0:
            for j in range(1, len(poly)):
                rem[i + j] ^= _qr_gf_mul(poly[j], coef)
    return rem[len(data):]


def _utf8_safe_truncate(raw: bytes, max_len: int) -> bytes:
    if len(raw) <= max_len:
        return raw
    cut = raw[:max_len]
    while cut and (cut[-1] & 0xC0) == 0x80:
        cut = cut[:-1]
    if cut and cut[-1] >= 0xC0:
        cut = cut[:-1]
    return cut


def generate_qr_matrix(text: str) -> List[List[bool]]:
    raw = text.encode("utf-8")
    specs = [(1, 21, 19, 7, []), (2, 25, 34, 10, [6, 18]), (3, 29, 55, 15, [6, 22]), (4, 33, 80, 20, [6, 26])]
    chosen = next((sp for sp in specs if len(raw) <= sp[2] - 2), specs[-1])
    raw = _utf8_safe_truncate(raw, chosen[2] - 2)
    n = len(raw)
    _, size, data_cw, ec_cw, aligns = chosen
    bits: List[int] = []

    def push(val: int, width: int):
        for i in range(width - 1, -1, -1):
            bits.append((val >> i) & 1)

    push(0b0100, 4)
    push(n, 8)
    for b in raw:
        push(b, 8)
    max_bits = data_cw * 8
    push(0, min(4, max_bits - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)
    pi = 0
    while len(bits) < max_bits:
        push((0xEC, 0x11)[pi % 2], 8)
        pi += 1

    data_bytes = [sum(bits[i + k] << (7 - k) for k in range(8)) for i in range(0, len(bits), 8)]
    all_bytes = data_bytes + _qr_rs_encode(data_bytes, ec_cw)
    all_bits = [(b >> (7 - k)) & 1 for b in all_bytes for k in range(8)]
    grid = [[False] * size for _ in range(size)]
    is_func = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: bool, func: bool = True):
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = bool(val)
            if func:
                is_func[r][c] = True

    for fr, fc in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = fr + dr, fc + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_center = 2 <= dr <= 4 and 2 <= dc <= 4
                    set_mod(r, c, in_outer and (on_border or in_center))
    for i in range(8, size - 8):
        set_mod(6, i, i % 2 == 0)
        set_mod(i, 6, i % 2 == 0)
    for ar in aligns:
        for ac in aligns:
            if is_func[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    set_mod(ar + dr, ac + dc, max(abs(dr), abs(dc)) != 1)
    set_mod(size - 8, 8, True)
    for i in range(9):
        if not is_func[8][i]:
            set_mod(8, i, False)
        if not is_func[i][8]:
            set_mod(i, 8, False)
    for i in range(8):
        set_mod(8, size - 1 - i, False)
        set_mod(size - 1 - i, 8, False)
    bit_idx, up, col = 0, True, size - 1
    while col > 0:
        if col == 6:
            col -= 1
        for r in (range(size - 1, -1, -1) if up else range(size)):
            for dc in (0, -1):
                c = col + dc
                if not is_func[r][c]:
                    b = all_bits[bit_idx] if bit_idx < len(all_bits) else 0
                    bit_idx += 1
                    if (r + c) % 2 == 0:
                        b ^= 1
                    grid[r][c] = bool(b)
        up = not up
        col -= 2
    fmt_bits = [1, 1, 1, 0, 1, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0]
    coords1 = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    coords2 = [
        (size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8), (size - 5, 8), (size - 6, 8), (size - 7, 8),
        (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5), (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1),
    ]
    for i, b in enumerate(fmt_bits):
        grid[coords1[i][0]][coords1[i][1]] = bool(b)
        grid[coords2[i][0]][coords2[i][1]] = bool(b)
    return grid


def format_for_natural_tts(text: str) -> str:
    """Metni doğal Türkçe seslendirme için temizler; URL, tarih ve sürüm numaralarını bozmaz."""
    t = text or ""
    # Önce URL'leri değiştir (aksi halde _ / işaretleri URL yapısını bozabilir)
    t = re.sub(r"https?://\S+", "bağlantı adresi", t)
    # Karşılaştırma ve matematik sembollerini okunabilir biçime çevir
    t = t.replace(">=", " büyük eşit ").replace("<=", " küçük eşit ").replace("!=", " eşit değil ")
    t = t.replace("\\frac", " bölü ").replace("\\sqrt", " karekök ")
    t = t.replace("\\times", " çarpı ").replace("\\cdot", " çarpı ").replace("\\pm", " artı eksi ")
    t = t.replace("^2", " karesi").replace("^3", " küpü")
    # Markdown/biçimlendirme karakterlerini temizle
    t = re.sub(r"```[\s\S]*?```", " kod bloğu ", t)
    t = re.sub(r"[*_`#>$]+", "", t)
    # Tarih (26.12.2026) ve sürüm (v35.10, 1.2.3) kalıplarını ondalık dönüşümünden koru
    protected: List[str] = []

    def _hold(match: re.Match) -> str:
        protected.append(match.group(0))
        return f"__TTS_HOLD_{len(protected) - 1}__"

    t = re.sub(r"\b\d{1,2}\.\d{1,2}\.\d{4}\b", _hold, t)
    t = re.sub(r"\b[vV]\d+(?:\.\d+)+\b", _hold, t)
    t = re.sub(r"\b\d+(?:\.\d+){2,}\b", _hold, t)
    # Yalnızca tek noktalı gerçek ondalık sayıları "virgül" ile oku
    t = re.sub(r"(?<![\d.])(\d+)\.(\d+)(?![\d.])", r"\1 virgül \2", t)
    for idx, orig in enumerate(protected):
        t = t.replace(f"__TTS_HOLD_{idx}__", orig)
    t = t.replace("km/s", "kilometre bölü saat").replace("°C", " derece")
    for abbr, spoken in (
        (r"\bAPI\b", "a pe i"), (r"\bSQL\b", "es kyu el"), (r"\bURL\b", "u re le"),
        (r"\bPDF\b", "pe de fe"), (r"\bYKS\b", "ye ka se"), (r"\bTYT\b", "te ye te"), (r"\bAYT\b", "a ye te"),
    ):
        t = re.sub(abbr, spoken, t)
    return re.sub(r"\s+", " ", t).strip()


def _safe_pow(base, exp, mod=None):
    if abs(exp) > 1000 or (isinstance(base, (int, float)) and abs(base) > 1e12 and abs(exp) > 10):
        raise ValueError("Üs veya taban çok büyük (güvenlik sınırı).")
    return pow(base, exp, mod) if mod is not None else pow(base, exp)


_SAFE_MATH_ENV = {
    "sin": lambda x: math.sin(math.radians(x)),
    "cos": lambda x: math.cos(math.radians(x)),
    "tan": lambda x: math.tan(math.radians(x)),
    "rad_sin": math.sin, "rad_cos": math.cos, "rad_tan": math.tan,
    "sqrt": math.sqrt, "log": math.log10, "ln": math.log,
    "abs": abs, "round": round, "pow": _safe_pow,
    "pi": math.pi, "e": math.e,
}


def _eval_math_node(node: ast.AST):
    if isinstance(node, ast.Expression):
        return _eval_math_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Yalnızca sayısal sabitler desteklenir.")
        return node.value
    if isinstance(node, ast.Name):
        if node.id in _SAFE_MATH_ENV and not callable(_SAFE_MATH_ENV[node.id]):
            return _SAFE_MATH_ENV[node.id]
        raise ValueError(f"Desteklenmeyen isim: {node.id}")
    if isinstance(node, ast.UnaryOp):
        val = _eval_math_node(node.operand)
        if isinstance(node.op, ast.UAdd):
            return +val
        if isinstance(node.op, ast.USub):
            return -val
        raise ValueError("Desteklenmeyen tekli işlem.")
    if isinstance(node, ast.BinOp):
        left, right = _eval_math_node(node.left), _eval_math_node(node.right)
        ops = {
            ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
            ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
            ast.FloorDiv: lambda a, b: a // b, ast.Mod: lambda a, b: a % b,
            ast.Pow: _safe_pow,
        }
        fn = ops.get(type(node.op))
        if fn is None:
            raise ValueError("Desteklenmeyen işlem.")
        return fn(left, right)
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in _SAFE_MATH_ENV and callable(_SAFE_MATH_ENV[node.func.id]):
            if node.keywords:
                raise ValueError("İsimli argüman desteklenmiyor.")
            return _SAFE_MATH_ENV[node.func.id](*[_eval_math_node(a) for a in node.args])
        raise ValueError("Desteklenmeyen fonksiyon.")
    raise ValueError("Desteklenmeyen ifade.")


def safe_eval_math(expr: str) -> str:
    clean = (expr or "").strip().replace("^", "**").replace(",", ".")
    if not clean:
        return "Hesaplanacak ifade girin (ör. /hesap (12*5)+sqrt(81))."
    if len(clean) > 200:
        return "Hesaplama hatası: İfade çok uzun."
    try:
        val = _eval_math_node(ast.parse(clean, mode="eval"))
        if isinstance(val, float):
            val = round(val, 6)
        elif isinstance(val, int) and val.bit_length() > 2048:
            raise ValueError("Sonuç çok büyük.")
        return f"Sonuç: {val}"
    except Exception as e:
        return f"Hesaplama hatası: {e}"


def parse_reminder_time(spec: str) -> Optional[float]:
    s = tr_lower((spec or "").strip())
    now_dt = datetime.now(TR_TZ)
    m = re.match(r"^(?:(yarın|yarin)\s+)?(\d{1,2}):(\d{2})$", s)
    if m:
        is_tmr = bool(m.group(1))
        hh, mm = int(m.group(2)), int(m.group(3))
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            target = now_dt.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if is_tmr or target <= now_dt:
                target += timedelta(days=1)
            return target.timestamp()
    if s.isdigit():
        return time.time() + max(1, int(s)) * 60
    return None


def write_os_clipboard(text: str) -> bool:
    try:
        if os.name == "nt":
            p = subprocess.Popen(
                [
                    "powershell", "-NoProfile", "-Command",
                    "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; Set-Clipboard -Value ([Console]::In.ReadToEnd())",
                ],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=win_creation_flags(),
            )
            p.communicate(input=(text or "").encode("utf-8"), timeout=5)
            return p.returncode == 0
        if hasattr(os, "uname") and os.uname().sysname == "Darwin":
            p = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
            p.communicate(input=(text or "").encode("utf-8"), timeout=5)
            return p.returncode == 0
        for cmd in (["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"], ["wl-copy"]):
            if shutil.which(cmd[0]):
                p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
                p.communicate(input=(text or "").encode("utf-8"), timeout=5)
                return p.returncode == 0
    except Exception:
        pass
    return False


def copy_to_windows_clipboard(text: str) -> bool:
    if os.name == "nt":
        try:
            p = subprocess.Popen(
                ["clip"], stdin=subprocess.PIPE, close_fds=True,
                creationflags=win_creation_flags(),
            )
            p.communicate(input=(text or "").encode("utf-16le"), timeout=5)
            return p.returncode == 0
        except Exception:
            pass
    return write_os_clipboard(text)


def read_os_clipboard() -> str:
    try:
        if os.name == "nt":
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-Clipboard"],
                text=True, encoding="utf-8", errors="replace", timeout=5,
                creationflags=win_creation_flags(),
            ).strip()
            if out:
                with clip_lock:
                    if not clip_history or clip_history[-1] != out:
                        clip_history.append(out[:2000])
                        if len(clip_history) > 15:
                            del clip_history[:-15]
            return out
        if hasattr(os, "uname") and os.uname().sysname == "Darwin":
            return subprocess.check_output(["pbpaste"], text=True, encoding="utf-8", errors="replace", timeout=5).strip()
        for cmd in (["xclip", "-selection", "clipboard", "-o"], ["xsel", "--clipboard", "--output"], ["wl-paste"]):
            if shutil.which(cmd[0]):
                return subprocess.check_output(cmd, text=True, encoding="utf-8", errors="replace", timeout=5).strip()
    except Exception:
        pass
    return ""


def push_undo(kind: str, payload: Dict[str, Any]):
    with undo_lock:
        undo_stack.append({"kind": kind, "payload": payload, "ts": time.time()})
        if len(undo_stack) > 15:
            del undo_stack[:-15]


def check_network_quick(timeout: float = 1.2) -> bool:
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53), ("www.google.com", 443)):
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except Exception:
            continue
    return False


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def cleanup_old_backups_if_large(max_mb: float = 500.0):
    try:
        files, total = [], 0
        for fn in os.listdir(BACKUP_DIR):
            fp = os.path.join(BACKUP_DIR, fn)
            if os.path.isfile(fp):
                sz = os.path.getsize(fp)
                total += sz
                files.append((os.path.getmtime(fp), sz, fp))
        if total <= max_mb * 1024 * 1024:
            return
        files.sort(key=lambda x: x[0])
        for _, sz, fp in files:
            if total <= (max_mb * 0.8) * 1024 * 1024:
                break
            try:
                os.remove(fp)
                total -= sz
            except OSError:
                pass
    except Exception:
        pass


def cleanup_old_voice_cache(max_age_sec: int = 3600):
    now = time.time()
    for f in glob.glob(os.path.join(AUDIO_DIR, "tts_*.mp3")):
        try:
            if (now - os.path.getmtime(f)) > max_age_sec:
                os.remove(f)
        except OSError:
            pass


def set_pending_confirmation(label: str, action_cb: Any):
    with pending_confirmation_lock:
        global pending_confirmation
        pending_confirmation = {"label": label, "cb": action_cb, "ts": time.time()}


def pop_pending_confirmation(max_age_sec: float = 120.0) -> Optional[Dict[str, Any]]:
    global pending_confirmation
    with pending_confirmation_lock:
        item = pending_confirmation
        pending_confirmation = None
        if item and (time.time() - item["ts"]) <= max_age_sec:
            return item
    return None


def peek_pending_confirmation(max_age_sec: float = 120.0) -> Optional[str]:
    with pending_confirmation_lock:
        item = pending_confirmation
        if item and (time.time() - item["ts"]) <= max_age_sec:
            return item["label"]
    return None
