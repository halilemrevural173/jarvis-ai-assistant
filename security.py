# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Güvenlik Modülü (DPAPI, PIN Hash/Lockout, Webhook Lockout, SSRF, Maskeleme, Şifreleme)."""

import base64
import ctypes
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import threading
import time
import urllib.parse
from ctypes import wintypes
from typing import Any, Callable, Dict, List, Optional, Tuple

from settings import (
    AUTH_STATE_FILE,
    GEMINI_API_KEYS,
    SECRETS_DPAPI_FILE,
    WEB_PANEL_PIN,
)

logger = logging.getLogger("jarvis")

# settings.push_ui_alert varsayılan olarak geç bağlanır (döngüsel import olmaz).
_alert_callback: Optional[Callable[..., None]] = None


def set_alert_callback(cb: Callable[..., None]) -> None:
    global _alert_callback
    _alert_callback = cb


def _emit_alert(msg: str, level: str = "warn") -> None:
    cb = _alert_callback
    if callable(cb):
        try:
            cb(msg, level=level)
            return
        except TypeError:
            try:
                cb(msg)
                return
            except Exception:
                pass
        except Exception:
            pass
    try:
        import settings as _settings
        if hasattr(_settings, "push_ui_alert"):
            _settings.push_ui_alert(msg, level=level)
            return
    except Exception:
        pass
    logger.info("Uyarı: %s", msg)


# =========================================================
# 1. WINDOWS DPAPI ANAHTAR KORUMA
# =========================================================
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def dpapi_protect_text(plain_text: str) -> str:
    if os.name != "nt" or not plain_text:
        return plain_text
    try:
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        crypt32.CryptProtectData.argtypes = [
            ctypes.POINTER(_DATA_BLOB), wintypes.LPCWSTR, ctypes.POINTER(_DATA_BLOB),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DATA_BLOB),
        ]
        crypt32.CryptProtectData.restype = wintypes.BOOL
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        raw = plain_text.encode("utf-8")
        in_buf = (ctypes.c_byte * len(raw)).from_buffer_copy(raw)
        in_blob = _DATA_BLOB(len(raw), in_buf)
        out_blob = _DATA_BLOB()
        ok = crypt32.CryptProtectData(
            ctypes.byref(in_blob), "JarvisSecrets", None, None, None,
            0x1, ctypes.byref(out_blob)
        )
        if not ok or not out_blob.pbData:
            return plain_text
        try:
            enc_bytes = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            return "DPAPI:" + base64.b64encode(enc_bytes).decode("ascii")
        finally:
            kernel32.LocalFree(out_blob.pbData)
    except Exception:
        return plain_text


def dpapi_unprotect_text(enc_text: str) -> str:
    if not enc_text or not enc_text.startswith("DPAPI:"):
        return enc_text
    if os.name != "nt":
        return ""
    try:
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        crypt32.CryptUnprotectData.argtypes = [
            ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(_DATA_BLOB),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DATA_BLOB),
        ]
        crypt32.CryptUnprotectData.restype = wintypes.BOOL
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        raw = base64.b64decode(enc_text[6:].encode("ascii"))
        in_buf = (ctypes.c_byte * len(raw)).from_buffer_copy(raw)
        in_blob = _DATA_BLOB(len(raw), in_buf)
        out_blob = _DATA_BLOB()
        ok = crypt32.CryptUnprotectData(
            ctypes.byref(in_blob), None, None, None, None,
            0x1, ctypes.byref(out_blob)
        )
        if not ok or not out_blob.pbData:
            return ""
        try:
            return ctypes.string_at(out_blob.pbData, out_blob.cbData).decode("utf-8")
        finally:
            kernel32.LocalFree(out_blob.pbData)
    except Exception:
        return ""


_dpapi_cache_lock = threading.Lock()
_CACHED_DPAPI_KEYS: Optional[List[str]] = None


def load_or_init_dpapi_keys() -> List[str]:
    global _CACHED_DPAPI_KEYS
    with _dpapi_cache_lock:
        if _CACHED_DPAPI_KEYS:
            return list(_CACHED_DPAPI_KEYS)
        keys = [k.strip() for k in GEMINI_API_KEYS if k and k.strip()]
        if os.name == "nt":
            if os.path.exists(SECRETS_DPAPI_FILE) and not keys:
                try:
                    with open(SECRETS_DPAPI_FILE, "r", encoding="utf-8") as f:
                        dec = dpapi_unprotect_text(f.read().strip())
                        loaded = [x.strip() for x in json.loads(dec) if isinstance(x, str) and x.strip()]
                        if loaded:
                            _CACHED_DPAPI_KEYS = loaded
                            return list(loaded)
                except Exception as e:
                    logger.warning("DPAPI anahtar okuma hatası: %s", e)
            if keys:
                try:
                    enc = dpapi_protect_text(json.dumps(keys))
                    if enc.startswith("DPAPI:"):
                        tmp = SECRETS_DPAPI_FILE + ".tmp"
                        with open(tmp, "w", encoding="utf-8") as f:
                            f.write(enc)
                        os.replace(tmp, SECRETS_DPAPI_FILE)
                except Exception:
                    pass
        if keys:
            _CACHED_DPAPI_KEYS = keys
        return list(keys)


# =========================================================
# 2. PIN HASH, LOCKOUT & WEB OTURUM YÖNETİMİ
# =========================================================
_WEAK_PINS = {
    "", "0000", "1111", "1234", "1405", "2222", "3333", "4321",
    "4444", "5555", "6666", "7777", "8888", "9999",
    "000000", "111111", "123456", "654321", "password", "admin",
}
_PBKDF2_ITERATIONS = 200_000
GENERATED_WEB_PIN_NOTICE: Optional[str] = None


def is_weak_pin(pin_val: str) -> bool:
    p = str(pin_val or "").strip()
    if len(p) < 6 or p.lower() in _WEAK_PINS:
        return True
    if len(set(p)) == 1:
        return True
    return False


def _hash_pin(pin_val: str, salt: bytes, iterations: int = _PBKDF2_ITERATIONS) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", str(pin_val or "").encode("utf-8"), salt, iterations)


def _hash_session_token(token: str) -> str:
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def _load_or_init_pin_credentials() -> Tuple[bytes, bytes, int, Optional[str]]:
    env_pin = str(WEB_PANEL_PIN or "").strip()
    if env_pin:
        if is_weak_pin(env_pin):
            logger.warning(
                "Güvenlik uyarısı: JARVIS_WEB_PIN zayıf görünüyor (en az 6 haneli benzersiz PIN önerilir)."
            )
        salt = secrets.token_bytes(16)
        return salt, _hash_pin(env_pin, salt, _PBKDF2_ITERATIONS), _PBKDF2_ITERATIONS, None

    if os.path.exists(AUTH_STATE_FILE):
        try:
            with open(AUTH_STATE_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
            salt = bytes.fromhex(str(raw["pin_salt"]))
            phash = bytes.fromhex(str(raw["pin_hash"]))
            iters = max(100_000, int(raw.get("iterations", _PBKDF2_ITERATIONS)))
            if len(salt) >= 16 and len(phash) == 32:
                return salt, phash, iters, None
        except Exception as e:
            logger.warning("auth_state.json okunamadı, yeni PIN oluşturulacak: %s", e)

    gen_pin = f"{secrets.randbelow(1_000_000):06d}"
    while is_weak_pin(gen_pin):
        gen_pin = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_bytes(16)
    phash = _hash_pin(gen_pin, salt, _PBKDF2_ITERATIONS)
    try:
        tmp = AUTH_STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "pin_salt": salt.hex(),
                    "pin_hash": phash.hex(),
                    "iterations": _PBKDF2_ITERATIONS,
                    "created_at": time.time(),
                },
                f,
                indent=2,
            )
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, AUTH_STATE_FILE)
    except Exception as e:
        logger.warning("auth_state.json kaydedilemedi: %s", e)
    return salt, phash, _PBKDF2_ITERATIONS, gen_pin


_PIN_SALT, _PIN_HASH, _PIN_ITERATIONS, GENERATED_WEB_PIN_NOTICE = _load_or_init_pin_credentials()
_pin_lockout_lock = threading.Lock()
_pin_failed_attempts: Dict[str, List[float]] = {}
_pin_locked_until: Dict[str, float] = {}
_webhook_lockout_lock = threading.Lock()
_webhook_failed_attempts: Dict[str, List[float]] = {}
_webhook_locked_until: Dict[str, float] = {}
_web_session_lock = threading.Lock()
_web_session_hashes: Dict[str, float] = {}
_session_store_ref = None
_WEB_SESSION_TTL = 86400.0


def bind_session_store(memory_store: Any):
    """Web oturum özetlerini (SHA-256) kalıcı SQLite deposuna bağlar."""
    global _session_store_ref
    with _web_session_lock:
        _session_store_ref = memory_store


def cleanup_expired_web_sessions() -> int:
    now = time.time()
    removed = 0
    with _web_session_lock:
        expired = [h for h, exp in _web_session_hashes.items() if exp <= now]
        for h in expired:
            _web_session_hashes.pop(h, None)
            removed += 1
        store = _session_store_ref
    if store is not None and hasattr(store, "cleanup_expired_web_sessions"):
        try:
            removed += int(store.cleanup_expired_web_sessions(now))
        except Exception:
            pass
    return removed


def verify_pin_with_lockout(client_ip: str, pin_candidate: str) -> Tuple[bool, str]:
    now = time.time()
    with _pin_lockout_lock:
        until = _pin_locked_until.get(client_ip, 0.0)
        if until > now:
            return False, f"Çok fazla hatalı PIN denemesi. {int(until - now)} sn sonra tekrar deneyin."
    cand_hash = _hash_pin(str(pin_candidate or ""), _PIN_SALT, _PIN_ITERATIONS)
    ok = secrets.compare_digest(_PIN_HASH, cand_hash)
    with _pin_lockout_lock:
        now = time.time()
        until = _pin_locked_until.get(client_ip, 0.0)
        if until > now:
            return False, f"Çok fazla hatalı PIN denemesi. {int(until - now)} sn sonra tekrar deneyin."
        if ok:
            _pin_failed_attempts.pop(client_ip, None)
            _pin_locked_until.pop(client_ip, None)
            return True, ""
        if len(_pin_failed_attempts) > 500:
            for k in [k for k, v in _pin_failed_attempts.items() if not v or now - max(v) >= 300]:
                _pin_failed_attempts.pop(k, None)
        if len(_pin_locked_until) > 500:
            for k in [k for k, u in _pin_locked_until.items() if u <= now]:
                _pin_locked_until.pop(k, None)
        hist = [t for t in _pin_failed_attempts.get(client_ip, []) if now - t < 300]
        hist.append(now)
        _pin_failed_attempts[client_ip] = hist
        if len(hist) >= 5:
            _pin_locked_until[client_ip] = now + 300.0
            _pin_failed_attempts[client_ip] = []
            _emit_alert(f"Güvenlik uyarısı: {client_ip} adresinden 5 hatalı PIN denemesi.")
            return False, "5 hatalı deneme nedeniyle 5 dakika kilitlendi."
        return False, "Hatalı şifre"


def check_webhook_lockout(client_ip: str) -> Tuple[bool, str]:
    now = time.time()
    with _webhook_lockout_lock:
        until = _webhook_locked_until.get(client_ip, 0.0)
        if until > now:
            return False, f"Çok fazla yetkisiz webhook denemesi. {int(until - now)} sn sonra tekrar deneyin."
        return True, ""


def record_webhook_result(client_ip: str, ok: bool):
    now = time.time()
    with _webhook_lockout_lock:
        if ok:
            _webhook_failed_attempts.pop(client_ip, None)
            _webhook_locked_until.pop(client_ip, None)
            return
        if len(_webhook_failed_attempts) > 500:
            for k in [k for k, v in _webhook_failed_attempts.items() if not v or now - max(v) >= 300]:
                _webhook_failed_attempts.pop(k, None)
        if len(_webhook_locked_until) > 500:
            for k in [k for k, u in _webhook_locked_until.items() if u <= now]:
                _webhook_locked_until.pop(k, None)
        hist = [t for t in _webhook_failed_attempts.get(client_ip, []) if now - t < 300]
        hist.append(now)
        _webhook_failed_attempts[client_ip] = hist
        if len(hist) >= 10:
            _webhook_locked_until[client_ip] = now + 300.0
            _webhook_failed_attempts[client_ip] = []
            _emit_alert(f"Güvenlik uyarısı: {client_ip} adresinden 10 yetkisiz webhook denemesi.")


def issue_web_session_token(client_ip: str = "", user_agent: str = "") -> str:
    now = time.time()
    expires_at = now + _WEB_SESSION_TTL
    tok = secrets.token_urlsafe(32)
    tok_hash = _hash_session_token(tok)
    with _web_session_lock:
        expired = [k for k, exp in _web_session_hashes.items() if exp <= now]
        for k in expired:
            _web_session_hashes.pop(k, None)
        if len(_web_session_hashes) >= 200:
            oldest_k = min(_web_session_hashes, key=lambda k: _web_session_hashes[k])
            _web_session_hashes.pop(oldest_k, None)
        _web_session_hashes[tok_hash] = expires_at
        store = _session_store_ref
    if store is not None and hasattr(store, "save_web_session"):
        try:
            store.save_web_session(tok_hash, expires_at, client_ip=client_ip, user_agent=user_agent)
        except Exception as e:
            logger.warning("Web oturumu SQLite'a kaydedilemedi: %s", e)
    return tok


def validate_web_session_token(token: str) -> bool:
    if not token or len(token) < 16:
        return False
    now = time.time()
    tok_hash = _hash_session_token(token)
    with _web_session_lock:
        exp = _web_session_hashes.get(tok_hash, 0.0)
        if exp > now:
            return True
        if tok_hash in _web_session_hashes:
            _web_session_hashes.pop(tok_hash, None)
        store = _session_store_ref
    if store is not None and hasattr(store, "has_valid_web_session"):
        try:
            if store.has_valid_web_session(tok_hash, now):
                return True
        except Exception:
            pass
    return False


def revoke_web_session_token(token: str) -> bool:
    if not token:
        return False
    tok_hash = _hash_session_token(token)
    removed = False
    with _web_session_lock:
        if _web_session_hashes.pop(tok_hash, None) is not None:
            removed = True
        store = _session_store_ref
    if store is not None and hasattr(store, "revoke_web_session"):
        try:
            removed = bool(store.revoke_web_session(tok_hash)) or removed
        except Exception:
            pass
    return removed


# =========================================================
# 3. GİZLİ VERİ MASKELEME, SSRF KORUMASI & YEDEK ŞİFRELEME
# =========================================================
def mask_sensitive_text(text: str) -> str:
    """API anahtarı, token, parola, IBAN ve kart numaralarını kaydedilmeden önce maskeler."""
    masked = text or ""
    masked = re.sub(r"AIza[0-9A-Za-z\-_]{20,}", "[API_KEY_GIZLENDI]", masked)
    masked = re.sub(r"AQ\.[0-9A-Za-z\-_.]{20,}", "[API_KEY_GIZLENDI]", masked)
    masked = re.sub(r"\bsk-(?:proj-|ant-)?[0-9A-Za-z\-_]{20,}", "[API_KEY_GIZLENDI]", masked)
    masked = re.sub(r"\b(?:gh[pousr]_[0-9A-Za-z]{20,}|github_pat_[0-9A-Za-z_]{22,})", "[TOKEN_GIZLENDI]", masked)
    masked = re.sub(r"\bxox[baprs]-[0-9A-Za-z\-]{10,}", "[TOKEN_GIZLENDI]", masked)
    masked = re.sub(r"\bya29\.[0-9A-Za-z\-_]{20,}", "[TOKEN_GIZLENDI]", masked)
    masked = re.sub(r"\b\d{8,11}:[0-9A-Za-z_-]{30,}\b", "[TOKEN_GIZLENDI]", masked)
    masked = re.sub(r"(?i)(Bearer\s+)[0-9A-Za-z\-_.=]{16,}", r"\1[TOKEN_GIZLENDI]", masked)
    masked = re.sub(
        r"(?i)\b(GEMINI_API_KEY|JARVIS_API_KEYS|JARVIS_NEURO_KEYS|JARVIS_WS_TOKEN|JARVIS_WEBHOOK_TOKEN|JARVIS_WEB_PIN|TELEGRAM_BOT_TOKEN|api_key|access_token|secret|password|parola|sifre|şifre)(\s*[:=]\s*)([^\s,;&'\"]+)",
        r"\1\2[GIZLI_DEGER]",
        masked,
    )
    masked = re.sub(r"(?i)([?&](?:token|api_key|key)=)[^&\s]+", r"\1[TOKEN_GIZLENDI]", masked)
    masked = re.sub(r"\bTR\d{2}(?:[ -]?[0-9A-Z]){16,24}\b", "[IBAN_GIZLENDI]", masked, flags=re.I)
    masked = re.sub(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)", "[KART_NO_GIZLENDI]", masked)
    return masked


_ALLOWED_PUBLIC_PORTS = {80, 443, 8080, 8443}
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")


def _is_ip_public_safe(ip_obj) -> bool:
    mapped = getattr(ip_obj, "ipv4_mapped", None)
    if mapped is not None:
        ip_obj = mapped
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    ):
        return False
    if ip_obj.version == 4 and ip_obj in _CGNAT_NET:
        return False
    return True


def is_safe_public_url(url: str) -> Tuple[bool, str]:
    """SSRF koruması: yalnızca kamuya açık http/https adreslerine ve güvenli portlara izin verir."""
    raw = str(url or "").strip()
    if not raw or any(ch in raw for ch in ("\r", "\n", "\x00")):
        return False, "Geçersiz URL."
    try:
        parsed = urllib.parse.urlparse(raw)
    except Exception:
        return False, "Geçersiz URL."
    if parsed.scheme.lower() not in ("http", "https"):
        return False, "Yalnızca http:// ve https:// adresleri desteklenir."
    if parsed.username is not None or parsed.password is not None:
        return False, "URL içinde kullanıcı adı/parola bilgisi güvenlik nedeniyle engellendi."
    try:
        port = parsed.port
    except ValueError:
        return False, "Geçersiz port."
    if port is not None and port not in _ALLOWED_PUBLIC_PORTS:
        return False, f"Güvenlik nedeniyle {port} portuna erişim engellendi."
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return False, "URL içinde geçerli alan adı yok."
    if (
        host in ("localhost", "ip6-localhost", "metadata.google.internal")
        or host.endswith(".local")
        or host.endswith(".internal")
    ):
        return False, "Yerel veya dahili adreslere erişim güvenlik nedeniyle engellendi."
    try:
        lit_ip = ipaddress.ip_address(host)
        if not _is_ip_public_safe(lit_ip):
            return False, "Güvenlik nedeniyle bu IP aralığına erişim engellendi."
        return True, ""
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, port or (443 if parsed.scheme.lower() == "https" else 80))
        if not infos:
            return False, "Alan adı çözümlenemedi."
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if not _is_ip_public_safe(ip):
                return False, "Güvenlik nedeniyle bu IP aralığına erişim engellendi."
    except socket.gaierror:
        return False, "Alan adı çözümlenemedi."
    except ValueError:
        return False, "Geçersiz IP adresi."
    return True, ""


def encrypt_bytes_with_password(data: bytes, password: str) -> bytes:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000, dklen=64)
    enc_key, mac_key = dk[:32], dk[32:]
    out = bytearray(len(data))
    blk = 0
    for i in range(0, len(data), 32):
        ks = hashlib.sha256(enc_key + blk.to_bytes(8, "big")).digest()
        chunk = data[i:i + 32]
        for j, b in enumerate(chunk):
            out[i + j] = b ^ ks[j]
        blk += 1
    body = b"JENC1" + salt + bytes(out)
    tag = hmac.new(mac_key, body, hashlib.sha256).digest()
    return body + tag


def decrypt_bytes_with_password(blob: bytes, password: str) -> bytes:
    if len(blob) < 5 + 16 + 32 or not blob.startswith(b"JENC1"):
        raise ValueError("Geçersiz şifreli yedek formatı.")
    body, tag = blob[:-32], blob[-32:]
    salt, cipher = body[5:21], body[21:]
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000, dklen=64)
    enc_key, mac_key = dk[:32], dk[32:]
    expected = hmac.new(mac_key, body, hashlib.sha256).digest()
    if not secrets.compare_digest(expected, tag):
        raise ValueError("Parola hatalı veya dosya bozulmuş.")
    out = bytearray(len(cipher))
    blk = 0
    for i in range(0, len(cipher), 32):
        ks = hashlib.sha256(enc_key + blk.to_bytes(8, "big")).digest()
        chunk = cipher[i:i + 32]
        for j, b in enumerate(chunk):
            out[i + j] = b ^ ks[j]
        blk += 1
    return bytes(out)
