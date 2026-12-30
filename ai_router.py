# -*- coding: utf-8 -*-
"""Robot Core v35.9 — Gemini Router (3 Kademeli Akıllı Yönlendirme + Ollama gemma3:4b) & 0-API Yerel Niyet Yönlendirici."""

import os
import re
import json
import time
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from typing import List, Optional, Dict, Any, Generator

from google import genai
from google.genai import types

import settings as _cfg
from settings import (
    NEURO_API_KEYS, GEMINI_MODELS, GEMINI_FAST_MODELS, MODEL_TIMEOUT_SECONDS, MODEL_BACKOFF_STEPS,
    KEY_COOLDOWN_SECONDS, TR_TZ, get_state, set_state, log_event, tr_lower,
    check_network_quick, api_key_stats, api_stats_lock,
    parse_reminder_time,
)
from security import load_or_init_dpapi_keys

tts_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="tts")
neuro_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="neuro")

_YKS_KEYWORDS = (
    "yks", "tyt", "ayt", "integral", "türev", "limit", "trigonometri",
    "geometri", "üçgen", "çember", "fonksiyon", "polinom", "fizik",
    "kimya", "biyoloji", "deneme", "net", "soru", "şıklı", "çözüm",
)

_CODE_OR_HEAVY_KEYWORDS = (
    "python", "javascript", "powershell", "sql", "esp32", "arduino",
    "traceback", "syntaxerror", "exception", "hata", "debug", "kod",
    "algoritma", "mimari", "karşılaştır", "analiz et",
)


@dataclass
class _OllamaResponse:
    text: str


_AUTH_OR_QUOTA_RE = re.compile(r"\b(401|403|429|RESOURCE_EXHAUSTED|QUOTA|API_KEY_INVALID|INVALID_API_KEY)\b", re.IGNORECASE)
_ollama_down_until: float = 0.0
_OLLAMA_DOWN_BACKOFF_SEC: float = 60.0


def _has_non_text_content(contents: Any) -> bool:
    """Görsel, ses veya ikili veri içeren istekleri metin-odaklı Ollama yerine buluta yönlendirmek için kontrol eder."""
    if isinstance(contents, list):
        for item in contents:
            if not isinstance(item, str):
                if getattr(item, "inline_data", None) is not None or getattr(item, "file_data", None) is not None:
                    return True
                parts = getattr(item, "parts", None) or []
                for p in parts:
                    if getattr(p, "inline_data", None) is not None or getattr(p, "file_data", None) is not None:
                        return True
    elif contents is not None and not isinstance(contents, str):
        if getattr(contents, "inline_data", None) is not None or getattr(contents, "file_data", None) is not None:
            return True
    return False


def _is_key_quota_or_auth_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (401, 403, 429):
        return True
    return bool(_AUTH_OR_QUOTA_RE.search(str(exc)))


def _is_ollama_temporarily_down() -> bool:
    return time.time() < _ollama_down_until


def _mark_ollama_down() -> None:
    global _ollama_down_until
    _ollama_down_until = time.time() + _OLLAMA_DOWN_BACKOFF_SEC


def _mark_ollama_up() -> None:
    global _ollama_down_until
    _ollama_down_until = 0.0


def is_yks_sensitive(contents: Any) -> bool:
    txt = tr_lower(_contents_to_text(contents))
    return any(k in txt for k in _YKS_KEYWORDS)


def _extract_item_text(item: Any) -> str:
    if item is None:
        return ""
    if isinstance(item, str):
        return item.strip()
    txt = getattr(item, "text", None)
    if isinstance(txt, str) and txt.strip():
        return txt.strip()
    parts = getattr(item, "parts", None)
    if parts:
        chunks = [_extract_item_text(p) for p in parts]
        return "\n".join(c for c in chunks if c)
    if isinstance(item, dict):
        if isinstance(item.get("text"), str):
            return item["text"].strip()
        if isinstance(item.get("parts"), list):
            chunks = [_extract_item_text(p) for p in item["parts"]]
            return "\n".join(c for c in chunks if c)
    return ""


def _contents_to_text(contents: Any) -> str:
    if isinstance(contents, str):
        return contents.strip()
    if isinstance(contents, list):
        parts = [_extract_item_text(c) for c in contents]
        return "\n".join(p for p in parts if p)
    extracted = _extract_item_text(contents)
    return extracted if extracted else str(contents or "").strip()


def classify_route_tier(
    contents: Any,
    config: Optional[types.GenerateContentConfig] = None,
    force_cloud: bool = False,
) -> str:
    """'cloud' veya 'local_ollama' döndürür (0-API katmanı try_local_intent'te çalışır)."""
    if force_cloud or not getattr(_cfg, "OLLAMA_ENABLED", True):
        return "cloud"
    # Görsel/ses içeren istekler her zaman bulut (Gemini) kullanmalı
    if _has_non_text_content(contents):
        return "cloud"
    # Ollama kısa süre önce erişilemediyse tekrar zaman aşımı bekleme
    if _is_ollama_temporarily_down():
        return "cloud"
    # Tool calling veya yapısal JSON şeması varsa her zaman bulut (Gemini) kullan
    if config is not None and (
        getattr(config, "tools", None)
        or getattr(config, "response_mime_type", None)
        or getattr(config, "response_schema", None)
    ):
        return "cloud"
    if is_yks_sensitive(contents):
        return "cloud"
    txt = _contents_to_text(contents)
    low = tr_lower(txt)
    if len(txt) > 350:
        return "cloud"
    if any(k in low for k in _CODE_OR_HEAVY_KEYWORDS):
        return "cloud"
    return "local_ollama"


def ollama_chat_fallback(
    contents: Any,
    model: Optional[str] = None,
    timeout: Optional[int] = None,
    keep_alive: Optional[str] = None,
) -> str:
    if not getattr(_cfg, "OLLAMA_ENABLED", True):
        raise RuntimeError("Ollama fallback devre dışı.")
    target_model = (model or getattr(_cfg, "OLLAMA_FALLBACK_MODEL", "gemma3:4b")).strip()
    base_url = str(getattr(_cfg, "OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")
    req_timeout = int(timeout or getattr(_cfg, "OLLAMA_TIMEOUT_SEC", 25))
    ka = str(getattr(_cfg, "OLLAMA_KEEP_ALIVE", "0") if keep_alive is None else keep_alive)
    temp = float(getattr(_cfg, "OLLAMA_TEMPERATURE", 0.3))

    user_txt = _contents_to_text(contents)
    payload = {
        "model": target_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Sen Robot Core sisteminin yerel yedek yanıt modusun. "
                    "Kısa ve net ol; YKS sayısal/fen sorularında kesin doğrulama yapamadığını belirt."
                ),
            },
            {"role": "user", "content": user_txt or "Merhaba"},
        ],
        "stream": False,
        "keep_alive": ka,
        "options": {"temperature": temp},
    }
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=req_timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            content = ((data.get("message") or {}).get("content") or "").strip()
            if not content:
                raise RuntimeError("Ollama boş yanıt döndürdü.")
            _mark_ollama_up()
            log_event(f"[OLLAMA] Yerel fallback yanıtı üretildi ({target_model}).")
            return f"[Yerel Yedek · {target_model}] {content}"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        _mark_ollama_down()
        raise RuntimeError(f"Ollama fallback başarısız: {exc}") from exc


def smart_ollama_fallback(
    contents: Any,
    model: Optional[str] = None,
    timeout: Optional[int] = None,
    keep_alive: Optional[str] = None,
) -> str:
    resp = ollama_chat_fallback(contents, model=model, timeout=timeout, keep_alive=keep_alive)
    if is_yks_sensitive(contents):
        lbl = (model or getattr(_cfg, "OLLAMA_FALLBACK_MODEL", "gemma3:4b")).strip()
        return (
            f"⚠️ [Yerel Taslak · {lbl} — YKS sayısal/fen sorusu olduğu için "
            "işlemi ve şıkkı elle/bulutla doğrula]\n" + resp
        )
    return resp


def ollama_stream_fallback(
    contents: Any,
    model: Optional[str] = None,
    timeout: Optional[int] = None,
    keep_alive: Optional[str] = None,
) -> Generator[str, None, None]:
    if not getattr(_cfg, "OLLAMA_ENABLED", True):
        raise RuntimeError("Ollama fallback devre dışı.")
    target_model = (model or getattr(_cfg, "OLLAMA_FALLBACK_MODEL", "gemma3:4b")).strip()
    base_url = str(getattr(_cfg, "OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")
    req_timeout = int(timeout or getattr(_cfg, "OLLAMA_TIMEOUT_SEC", 25))
    ka = str(getattr(_cfg, "OLLAMA_KEEP_ALIVE", "0") if keep_alive is None else keep_alive)
    temp = float(getattr(_cfg, "OLLAMA_TEMPERATURE", 0.3))

    user_txt = _contents_to_text(contents)
    payload = {
        "model": target_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Sen Robot Core sisteminin yerel yedek yanıt modusun. "
                    "Kısa ve net ol; YKS sayısal/fen sorularında kesin doğrulama yapamadığını belirt."
                ),
            },
            {"role": "user", "content": user_txt or "Merhaba"},
        ],
        "stream": True,
        "keep_alive": ka,
        "options": {"temperature": temp},
    }
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    prefix = (
        f"⚠️ [Yerel Taslak · {target_model} — YKS sayısal/fen sorusu olduğu için "
        "işlemi ve şıkkı elle/bulutla doğrula]\n"
        if is_yks_sensitive(contents)
        else ""
    )
    yielded_prefix = False
    try:
        with urllib.request.urlopen(req, timeout=req_timeout) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                obj = json.loads(line)
                piece = ((obj.get("message") or {}).get("content") or "")
                if piece:
                    if not yielded_prefix:
                        yielded_prefix = True
                        yield f"{prefix}[Yerel Yedek · {target_model}] "
                    yield piece
                if obj.get("done"):
                    break
        _mark_ollama_up()
        set_state("active_model", target_model)
        log_event(f"[OLLAMA] Yerel stream fallback tamamlandı ({target_model}).")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        _mark_ollama_down()
        raise RuntimeError(f"Ollama stream fallback başarısız: {exc}") from exc


class GeminiRouter:
    def __init__(self, max_workers: int = 8, hung_threshold: int = 4):
        self.lock = threading.RLock()
        self.clients: Dict[str, genai.Client] = {}
        self.key_cooldown: Dict[str, float] = {}
        self.model_cooldown: Dict[str, float] = {}
        self.model_fail_count: Dict[str, int] = {}
        self._max_workers = max(2, int(max_workers))
        self._hung_threshold = max(1, int(hung_threshold))
        self._hung_count = 0
        self._pool_gen = 1
        self._shutdown = False
        self.executor = ThreadPoolExecutor(
            max_workers=self._max_workers,
            thread_name_prefix=f"gemini-p{self._pool_gen}",
        )

    def _get_executor(self) -> ThreadPoolExecutor:
        with self.lock:
            return self.executor

    def _rotate_executor_locked(self, reason: str = ""):
        if self._shutdown:
            return
        old_pool = self.executor
        self._pool_gen += 1
        self._hung_count = 0
        self.executor = ThreadPoolExecutor(
            max_workers=self._max_workers,
            thread_name_prefix=f"gemini-p{self._pool_gen}",
        )
        try:
            old_pool.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            old_pool.shutdown(wait=False)
        except Exception as e:
            log_event(f"[ROUTER] Eski havuz kapatma uyarısı: {e}")
        log_event(f"[ROUTER] Havuz rotasyonu yapıldı -> p{self._pool_gen} ({reason or 'asılı thread koruması'}).")

    def _record_hung(self, model_name: str):
        with self.lock:
            self._hung_count += 1
            if self._hung_count >= self._hung_threshold:
                self._rotate_executor_locked(f"{self._hung_count} zaman aşımı / son: {model_name}")

    def shutdown(self, wait: bool = False):
        with self.lock:
            self._shutdown = True
            pool = self.executor
        try:
            pool.shutdown(wait=wait, cancel_futures=True)
        except TypeError:
            pool.shutdown(wait=wait)
        except Exception as e:
            log_event(f"[ROUTER] Havuz kapatma uyarısı: {e}")

    def _apply_model_backoff(self, model_name: str) -> int:
        cnt = self.model_fail_count.get(model_name, 0) + 1
        self.model_fail_count[model_name] = cnt
        idx = min(len(MODEL_BACKOFF_STEPS) - 1, cnt - 1)
        cd = MODEL_BACKOFF_STEPS[idx]
        self.model_cooldown[model_name] = time.time() + cd
        return cd

    def get_active_keys(self, for_neuro: bool = False) -> List[str]:
        now = time.time()
        neuro_on = bool(get_state("neuro_enabled"))
        neuro_pool = [k.strip() for k in NEURO_API_KEYS if k and k.strip()]
        primary_pool = [k for k in load_or_init_dpapi_keys() if k not in neuro_pool]
        env_k = os.getenv("GEMINI_API_KEY", "").strip()
        if env_k and env_k not in primary_pool and env_k not in neuro_pool:
            primary_pool.insert(0, env_k)

        if for_neuro:
            return list(neuro_pool) if neuro_on else []
        keys = list(primary_pool) if neuro_on else (list(primary_pool) + [k for k in neuro_pool if k not in primary_pool])

        with self.lock:
            ready = [k for k in keys if self.key_cooldown.get(k, 0.0) <= now]
            cooling = [k for k in keys if self.key_cooldown.get(k, 0.0) > now]
            return ready + cooling

    def diagnostics(self) -> str:
        now = time.time()
        keys = self.get_active_keys()
        with self.lock:
            cool_k = sum(1 for k in keys if self.key_cooldown.get(k, 0.0) > now)
            cool_m = [f"{m}({int(ts - now)}s)" for m, ts in self.model_cooldown.items() if ts > now]
            pool_gen = self._pool_gen
            hung_cnt = self._hung_count
        return (
            f"API Anahtarları: {len(keys) - cool_k}/{len(keys)} hazır | "
            f"Aktif Model: {get_state('active_model')} | "
            f"Havuz: p{pool_gen} (asılı: {hung_cnt}/{self._hung_threshold}) | "
            f"Soğumadaki Modeller: {', '.join(cool_m) if cool_m else 'Yok'}"
        )

    def _get_client(self, key: str) -> genai.Client:
        with self.lock:
            if key not in self.clients:
                self.clients[key] = genai.Client(api_key=key)
            return self.clients[key]

    def _ordered_models(self, fast: bool) -> List[str]:
        now = time.time()
        base = list(GEMINI_FAST_MODELS) + list(GEMINI_MODELS) if fast else list(GEMINI_MODELS)
        seen = set()
        dedup = [m for m in base if not (m in seen or seen.add(m))]
        with self.lock:
            ready = [m for m in dedup if self.model_cooldown.get(m, 0.0) <= now]
            cooling = [m for m in dedup if self.model_cooldown.get(m, 0.0) > now]
            return ready + cooling

    def _try_ollama_raw(self, contents: Any, reason: str) -> Optional[_OllamaResponse]:
        if not getattr(_cfg, "OLLAMA_ENABLED", True):
            return None
        try:
            log_event(f"[OLLAMA] Bulut yedeğine geçiliyor ({reason}).")
            txt = smart_ollama_fallback(contents)
            set_state("active_model", getattr(_cfg, "OLLAMA_FALLBACK_MODEL", "gemma3:4b"))
            return _OllamaResponse(text=txt)
        except Exception as ollama_err:
            log_event(f"[OLLAMA] Yedek de başarısız: {ollama_err}")
            return None

    def generate_raw(
        self,
        contents: Any,
        config: Optional[types.GenerateContentConfig] = None,
        fast: bool = False,
        timeout: int = MODEL_TIMEOUT_SECONDS,
    ) -> Any:
        # 3-kademeli akıllı yönlendirme: basit / YKS-dışı / araçsız isteklerde önce Ollama
        if getattr(_cfg, "OLLAMA_SMART_ROUTE", True):
            if classify_route_tier(contents, config=config) == "local_ollama":
                fb = self._try_ollama_raw(contents, "akıllı yönlendirme (yerel öncelikli)")
                if fb is not None:
                    return fb

        keys = self.get_active_keys()
        if not keys:
            fb = self._try_ollama_raw(contents, "API anahtarı yok")
            if fb is not None:
                return fb
            raise RuntimeError("GEMINI_API_KEYS boş! Lütfen en az bir API anahtarı gir (veya secrets.dpapi / GEMINI_API_KEY kullan).")
        if not check_network_quick(timeout=1.2):
            fb = self._try_ollama_raw(contents, "çevrimdışı")
            if fb is not None:
                return fb
            raise ConnectionError("İnternet bağlantısı yok (çevrimdışı mod).")
        ordered_models = self._ordered_models(fast)
        last_err = None
        for api_key in keys:
            cli = self._get_client(api_key)
            k_tag = api_key[-6:]
            for model_name in ordered_models:
                t0 = time.time()
                fut = None
                try:
                    fut = self._get_executor().submit(
                        cli.models.generate_content,
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                    res = fut.result(timeout=timeout)
                    with self.lock:
                        self.model_cooldown.pop(model_name, None)
                        self.model_fail_count.pop(model_name, None)
                        self.key_cooldown.pop(api_key, None)
                    with api_stats_lock:
                        st = api_key_stats.setdefault(k_tag, {"ok": 0, "err": 0})
                        st["ok"] += 1
                    set_state("active_model", model_name)
                    set_state("last_latency_sec", round(time.time() - t0, 2))
                    return res
                except FutureTimeoutError:
                    if fut is not None:
                        fut.cancel()
                    last_err = TimeoutError(f"{model_name} zaman aşımı")
                    with api_stats_lock:
                        st = api_key_stats.setdefault(k_tag, {"ok": 0, "err": 0})
                        st["err"] += 1
                    with self.lock:
                        cd = self._apply_model_backoff(model_name)
                    self._record_hung(model_name)
                    log_event(f"Model zaman aşımı ({model_name}), {cd}s soğumaya alındı -> yedeğe geçiliyor.")
                except Exception as e:
                    last_err = e
                    with api_stats_lock:
                        st = api_key_stats.setdefault(k_tag, {"ok": 0, "err": 0})
                        st["err"] += 1
                    if _is_key_quota_or_auth_error(e):
                        with self.lock:
                            self.key_cooldown[api_key] = time.time() + KEY_COOLDOWN_SECONDS
                        log_event(f"API anahtarı kota/yetki hatası (...{k_tag}): {e} -> yedek anahtara geçiliyor.")
                        break
                    with self.lock:
                        cd = self._apply_model_backoff(model_name)
                    log_event(f"Model yoğun/hatalı ({model_name}): {e} -> {cd}s soğuma.")
        fb = self._try_ollama_raw(contents, f"tüm Gemini modelleri başarısız: {last_err}")
        if fb is not None:
            return fb
        raise last_err or RuntimeError("Tüm Gemini modelleri başarısız oldu.")

    def generate(self, prompt: str, fast: bool = False, timeout: int = MODEL_TIMEOUT_SECONDS) -> str:
        res = self.generate_raw(prompt, fast=fast, timeout=timeout)
        return (getattr(res, "text", None) or "").strip()

    def generate_stream(
        self,
        contents: Any,
        config: Optional[types.GenerateContentConfig] = None,
        fast: bool = False,
        timeout: int = MODEL_TIMEOUT_SECONDS,
    ) -> Generator[str, None, None]:
        """Gerçek streaming metin akışı (3 Kademeli Akıllı Yönlendirme + Ollama gemma3:4b fallback)."""
        if getattr(_cfg, "OLLAMA_SMART_ROUTE", True):
            if classify_route_tier(contents, config=config) == "local_ollama":
                emitted = False
                try:
                    for piece in ollama_stream_fallback(contents):
                        emitted = True
                        yield piece
                    return
                except Exception as ollama_err:
                    if emitted:
                        log_event(f"[OLLAMA] Akış yarıda kesildi (çift yanıt engellendi): {ollama_err}")
                        raise
                    log_event(f"[OLLAMA] Akıllı yönlendirme atlandı, Gemini'ye geçiliyor: {ollama_err}")

        keys = self.get_active_keys()
        if not keys:
            if getattr(_cfg, "OLLAMA_ENABLED", True):
                yield from ollama_stream_fallback(contents)
                return
            raise RuntimeError("GEMINI_API_KEYS boş!")
        if not check_network_quick(timeout=1.2):
            if getattr(_cfg, "OLLAMA_ENABLED", True):
                yield from ollama_stream_fallback(contents)
                return
            raise ConnectionError("İnternet bağlantısı yok (çevrimdışı mod).")
        ordered_models = self._ordered_models(fast)
        last_err = None
        for api_key in keys:
            cli = self._get_client(api_key)
            k_tag = api_key[-6:]
            for model_name in ordered_models:
                t0 = time.time()
                yielded = False
                fut = None
                try:
                    fut = self._get_executor().submit(
                        cli.models.generate_content_stream,
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                    stream = fut.result(timeout=timeout)
                    for chunk in stream:
                        txt = getattr(chunk, "text", None) or ""
                        if txt:
                            yielded = True
                            yield txt
                    with self.lock:
                        self.model_cooldown.pop(model_name, None)
                        self.model_fail_count.pop(model_name, None)
                        self.key_cooldown.pop(api_key, None)
                    with api_stats_lock:
                        st = api_key_stats.setdefault(k_tag, {"ok": 0, "err": 0})
                        st["ok"] += 1
                    set_state("active_model", model_name)
                    set_state("last_latency_sec", round(time.time() - t0, 2))
                    return
                except FutureTimeoutError:
                    if fut is not None:
                        fut.cancel()
                    last_err = TimeoutError(f"{model_name} stream zaman aşımı")
                    with api_stats_lock:
                        st = api_key_stats.setdefault(k_tag, {"ok": 0, "err": 0})
                        st["err"] += 1
                    with self.lock:
                        cd = self._apply_model_backoff(model_name)
                    self._record_hung(model_name)
                    log_event(f"[STREAM] Zaman aşımı ({model_name}), {cd}s soğuma -> yedeğe geçiliyor.")
                except Exception as e:
                    last_err = e
                    with api_stats_lock:
                        st = api_key_stats.setdefault(k_tag, {"ok": 0, "err": 0})
                        st["err"] += 1
                    if yielded:
                        log_event(f"[STREAM] Akış yarıda kesildi ({model_name}): {e}")
                        raise
                    if _is_key_quota_or_auth_error(e):
                        with self.lock:
                            self.key_cooldown[api_key] = time.time() + KEY_COOLDOWN_SECONDS
                        log_event(f"[STREAM] API kota/yetki hatası (...{k_tag}): {e} -> yedek anahtar.")
                        break
                    with self.lock:
                        cd = self._apply_model_backoff(model_name)
                    log_event(f"[STREAM] Model hatası ({model_name}): {e} -> {cd}s soğuma.")
        if getattr(_cfg, "OLLAMA_ENABLED", True):
            try:
                yield from ollama_stream_fallback(contents)
                return
            except Exception as ollama_err:
                log_event(f"[OLLAMA] Stream yedek de başarısız: {ollama_err}")
        raise last_err or RuntimeError("Akışlı yanıt başarısız oldu.")


ai_router = GeminiRouter()


def try_local_intent(user_text: str, memory, suite, run_scene_fn=None) -> Optional[str]:
    """0 API yerel doğal dil niyet yönlendirici (~5-50 ms yanıt)."""
    raw = (user_text or "").strip()
    if not raw or raw.startswith("/"):
        return None
    low = tr_lower(raw)

    if re.fullmatch(r"(?:saat\s+kaç|saat\s+kac|şuan\s+saat\s+kaç|saati\s+söyle|saat\??)", low):
        return f"Şu an saat {datetime.now(TR_TZ).strftime('%H:%M')} ({datetime.now(TR_TZ).strftime('%d.%m.%Y')})."

    m_pomo = re.fullmatch(r"(?:(\d{1,3})\s*(?:dk|dakika)\s*)?(?:pomo|pomodoro)\s*(?:başlat|baslat|aç|ac)?", low)
    if m_pomo:
        mins = int(m_pomo.group(1)) if m_pomo.group(1) else 25
        return suite.start_pomodoro(mins, "Odak")
    if re.fullmatch(r"(?:pomo|pomodoro)\s*(?:dur|durdur|bitir|kapat)", low):
        return suite.stop_pomodoro()
    if re.fullmatch(r"(?:pomo|pomodoro)\s*(?:durum|kaç\s*dk\s*kaldı|ne\s*kadar\s*kaldı)", low):
        return suite.pomo_status()

    m_task = re.match(r"^(?:görev\s+ekle|gorev\s+ekle|yapılacak\s+ekle)[:\s]+(.+)$", raw, flags=re.I)
    if m_task:
        title = m_task.group(1).strip()
        memory.add_task(title)
        return f"Görev eklendi (0 API): {title}"
    if re.fullmatch(r"(?:görevlerim|gorevlerim|açık\s+görevler|görev\s+listesi)", low):
        ts = memory.get_tasks()
        return ("Açık görevlerin:\n" + "\n".join(f"- #{t['id']} {t['title']}" for t in ts)) if ts else "Açık görev yok."

    m_rem1 = re.match(r"^(\d{1,2}:\d{2})(?:'?(?:da|de|ta|te))?\s+(.+?)\s*(?:hatırlat|hatirlat)\.?$", raw, flags=re.I)
    if m_rem1:
        ts = parse_reminder_time(m_rem1.group(1))
        if ts:
            msg = m_rem1.group(2).strip()
            rid = memory.add_reminder(msg, ts, "none")
            return f"#{rid} hatırlatıcı {datetime.fromtimestamp(ts, TR_TZ).strftime('%d.%m %H:%M')} için kuruldu (0 API): {msg}"
    m_rem2 = re.match(r"^(\d{1,3})\s*(?:dk|dakika)\s*sonra\s+(.+?)\s*(?:hatırlat|hatirlat)\.?$", raw, flags=re.I)
    if m_rem2:
        mins = max(1, int(m_rem2.group(1)))
        msg = m_rem2.group(2).strip()
        ts = time.time() + mins * 60
        rid = memory.add_reminder(msg, ts, "none")
        return f"#{rid} hatırlatıcı {mins} dk sonrası için kuruldu (0 API): {msg}"

    if run_scene_fn:
        m_sc = re.fullmatch(r"(çalışma|calisma|maç|mac|film|uyku)\s+(?:modu|sahnesi|modunu\s+aç|sahnesini\s+aç)", low)
        if m_sc:
            key = {"çalışma": "calisma", "calisma": "calisma", "maç": "mac", "mac": "mac", "film": "film", "uyku": "uyku"}[m_sc.group(1)]
            return run_scene_fn(key)

    if re.fullmatch(r"(?:hava\s+nasıl|hava\s+nasil|hava\s+durumu)", low):
        return suite.get_weather()
    from profile_config import get_favorite_clubs as _gfc
        _fc_rx = "|".join(re.escape(c.lower()) for c in _gfc() if c.strip()) or "takım"
        if re.fullmatch(rf"(?:{_fc_rx})\s+(?:maç\s+)?(?:takvimi|fikstür|fikstur|programı|programi)", low):
        return suite.get_gs_info("fixtures")
    from profile_config import get_favorite_clubs as _gfc
        _fc_rx2 = "|".join(re.escape(c.lower()) for c in _gfc() if c.strip()) or "takım"
        if re.fullmatch(rf"(?:{_fc_rx2})\s+(?:maçı\s+ne\s+zaman|maci\s+ne\s+zaman|maç|mac)", low):
        return suite.get_gs_matchday_summary()
    if re.fullmatch(r"(?:f1\s+ne\s+zaman|sıradaki\s+f1|f1\s+yarışı)", low):
        return suite.get_f1_next()

    return None


# =========================================================
# ÇOK ADIMLI AJAN DÖNGÜSÜ (ReAct / Tool Chaining)
# =========================================================
def run_agent_loop(
    prompt: str,
    tools: List[Any],
    system_instruction: Optional[str] = None,
    max_steps: int = 6,
    fast: bool = False,
    timeout: int = MODEL_TIMEOUT_SECONDS,
    on_step: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Kontrollü çok adımlı araç zinciri (ReAct) döngüsü.
    Dönüş: {"text": str, "steps": list[dict], "stopped_reason": str}
    """
    tool_map: Dict[str, Any] = {}
    for fn in tools or []:
        name = getattr(fn, "__name__", None)
        if callable(fn) and name and name != "<lambda>":
            tool_map[name] = fn

    afc_disable = None
    try:
        afc_disable = types.AutomaticFunctionCallingConfig(disable=True)
    except Exception:
        afc_disable = None

    cfg_kwargs: Dict[str, Any] = {
        "tools": list(tool_map.values()),
        "temperature": 0.2,
    }
    if system_instruction:
        cfg_kwargs["system_instruction"] = system_instruction
    if afc_disable is not None:
        cfg_kwargs["automatic_function_calling"] = afc_disable

    cfg = types.GenerateContentConfig(**cfg_kwargs)
    conversation: List[Any] = [
        types.Content(role="user", parts=[types.Part.from_text(text=str(prompt or ""))])
    ]

    steps_trace: List[Dict[str, Any]] = []
    limit = max(1, min(12, int(max_steps)))

    for step in range(1, limit + 1):
        res = ai_router.generate_raw(conversation, config=cfg, fast=fast, timeout=timeout)

        fcalls = getattr(res, "function_calls", None) or []
        if not fcalls:
            final_text = (getattr(res, "text", None) or "").strip()
            return {
                "text": final_text or "(Ajan boş yanıt döndürdü.)",
                "steps": steps_trace,
                "stopped_reason": "completed",
            }

        cands = getattr(res, "candidates", None) or []
        if cands and getattr(cands[0], "content", None) is not None:
            conversation.append(cands[0].content)

        response_parts = []
        for fc in fcalls:
            fn_name = str(getattr(fc, "name", "") or "")
            raw_args = getattr(fc, "args", None) or {}
            fn_args = dict(raw_args) if isinstance(raw_args, dict) else {}

            target_fn = tool_map.get(fn_name)
            if target_fn is None:
                tool_out = f"Hata: '{fn_name}' adlı araç bulunamadı."
                ok = False
            else:
                try:
                    out_val = target_fn(**fn_args)
                    tool_out = str(out_val)
                    ok = True
                except Exception as exc:
                    tool_out = f"Araç çalıştırma hatası ({fn_name}): {exc}"
                    ok = False

            if len(tool_out) > 6000:
                tool_out = tool_out[:6000] + "\n...[çıktı kısaltıldı]"

            entry = {
                "step": step,
                "tool": fn_name,
                "args": fn_args,
                "ok": ok,
                "preview": tool_out[:240],
            }
            steps_trace.append(entry)
            log_event(f"[AGENT] Adım {step}/{limit} -> {fn_name} (ok={ok})")
            if callable(on_step):
                try:
                    on_step(entry)
                except Exception:
                    pass

            response_parts.append(
                types.Part.from_function_response(
                    name=fn_name,
                    response={"result": tool_out},
                )
            )

        conversation.append(types.Content(role="user", parts=response_parts))

    summary_cfg = types.GenerateContentConfig(
        system_instruction=system_instruction or "Adım sınırına ulaşıldı. Yapılanları kısa ve net özetle.",
        temperature=0.2,
    )
    conversation.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text="Maksimum araç adımına ulaşıldı. Şu ana kadar topladığın bilgilerle kullanıcıya net bir sonuç özeti yaz.")],
        )
    )
    final_res = ai_router.generate_raw(conversation, config=summary_cfg, fast=fast, timeout=timeout)
    return {
        "text": (getattr(final_res, "text", None) or "").strip() or "Adım sınırına ulaşıldı.",
        "steps": steps_trace,
        "stopped_reason": "max_steps",
    }


# --- v35.9+ Otomatik Bağlantı: local_router (0 ms) + self_heal (Circuit Breaker) ---
def route_with_local_and_heal(prompt: str, suite=None, fallback_fn=None) -> str:
    """Önce 0 ms yerel komutları dener, gerekirse fallback_fn çağırıp self_heal ile korur."""
    try:
        from local_router import try_local_intent
        local_ans = try_local_intent(prompt, suite=suite)
        if local_ans is not None:
            return local_ans
    except Exception:
        pass

    try:
        import self_heal
        if self_heal.is_tripped("ai_router"):
            try:
                return smart_ollama_fallback(prompt)
            except Exception:
                pass
            return "AI servisi geçici olarak beklemeye alındı, lütfen biraz sonra tekrar dene."
    except Exception:
        self_heal = None

    try:
        res = fallback_fn(prompt) if callable(fallback_fn) else generate(prompt)
        if self_heal:
            self_heal.record_success("ai_router")
        return res
    except Exception as exc:
        if self_heal:
            self_heal.record_error("ai_router", exc)
        try:
            return smart_ollama_fallback(prompt)
        except Exception:
            pass
        raise
