# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Seslendirme (Aşama 3: Nesil Sayacıyla Yarışsız İptal + Thread-Safe WakeWord)."""

import os
import re
import glob
import time
import math
import array
import queue
import random
import asyncio
import itertools
import threading
import subprocess
from datetime import datetime
from typing import Tuple, Optional, Callable

import settings as _cfg
from settings import (
    HAS_PYGAME, HAS_EDGE_TTS, HAS_OPENWAKEWORD, HAS_PYAUDIO,
    AUDIO_DIR, TR_TZ, ASSISTANT_NAME, VOICE_TR, VOICE_EN,
    VOICE_OPTIONS_TR, VOICE_OPTIONS_EN, VOICE_PROFILES,
    get_state, set_state, log_event, tr_lower, save_settings_atomic,
    format_for_natural_tts, telemetry_lock, telemetry_data, win_creation_flags,
)
from ai_router import tts_executor

if HAS_PYGAME:
    import pygame
if HAS_EDGE_TTS:
    import edge_tts

speak_lock = threading.Lock()
_AUDIO_LOCAL_LOCK = threading.Lock()
_tts_counter = itertools.count(1)
_tts_loop = asyncio.new_event_loop()

# Aşama 3: Yarışsız (race-free) TTS iptal için nesil sayacı
_tts_gen_lock = threading.Lock()
_tts_gen = 0


def _current_tts_gen() -> int:
    with _tts_gen_lock:
        return _tts_gen


def _begin_tts_gen() -> int:
    global _tts_gen
    with _tts_gen_lock:
        _tts_gen += 1
        set_state("interrupt_speech", False)
        return _tts_gen


def _bump_tts_gen() -> int:
    global _tts_gen
    with _tts_gen_lock:
        _tts_gen += 1
        return _tts_gen


def _is_tts_gen_current(gen: Optional[int]) -> bool:
    if gen is None:
        return not get_state("interrupt_speech")
    with _tts_gen_lock:
        return (gen == _tts_gen) and (not get_state("interrupt_speech"))


def _run_tts_loop():
    asyncio.set_event_loop(_tts_loop)
    try:
        _tts_loop.run_forever()
    finally:
        try:
            _tts_loop.close()
        except Exception:
            pass


_tts_thread = threading.Thread(target=_run_tts_loop, daemon=True, name="tts-loop")
_tts_thread.start()

# Streaming cümleleri için sıralı FIFO TTS kuyruğu
_tts_q: "queue.Queue[Optional[Tuple[str, bool, int]]]" = queue.Queue()
_tts_q_stop = threading.Event()


def _tts_queue_worker():
    while not _tts_q_stop.is_set():
        try:
            item = _tts_q.get(timeout=0.5)
        except queue.Empty:
            continue
        if item is None:
            _tts_q.task_done()
            break
        sentence, force, gen = item
        try:
            if _is_tts_gen_current(gen) and get_state("running"):
                speak_sentence_immediate(sentence, force=force, gen=gen)
        except Exception as e:
            log_event(f"[TTS-Q] Kuyruk okuma hatası: {e}")
        finally:
            _tts_q.task_done()


_tts_q_thread = threading.Thread(target=_tts_queue_worker, daemon=True, name="tts-queue")
_tts_q_thread.start()

_AMBIENT_CHAN = None
_AMBIENT_SND = None
_BINAURAL_CHAN = None
_BINAURAL_SND = None


def clear_tts_queue():
    _bump_tts_gen()
    while True:
        try:
            _tts_q.get_nowait()
            _tts_q.task_done()
        except queue.Empty:
            break


def begin_tts_stream() -> int:
    """Yeni streaming TTS akışı başlatmadan önce kuyruğu temizler ve interrupt_speech bayrağını sıfırlar."""
    clear_tts_queue()
    return _begin_tts_gen()


def enqueue_tts_sentence(sentence: str, force: bool = False):
    clean = (sentence or "").strip()
    if clean and get_state("running"):
        _tts_q.put((clean, force, _current_tts_gen()))


def init_audio_mixer() -> bool:
    """pygame.mixer'ı thread-safe olarak başlatır; zaten açıksa True döner."""
    if not HAS_PYGAME:
        log_event("[MIXER] pygame kurulu değil — MP3/earcon devre dışı (yalnızca çevrimdışı SAPI).")
        return False
    with _AUDIO_LOCAL_LOCK:
        info = pygame.mixer.get_init()
        if info:
            return True
        try:
            pygame.mixer.init(frequency=24000, size=-16, channels=2, buffer=1024)
            info = pygame.mixer.get_init()
            log_event(f"[MIXER] Başlatıldı: {info}")
            return bool(info)
        except Exception as e:
            try:
                pygame.mixer.init(frequency=22050, size=-16, channels=2)
                info = pygame.mixer.get_init()
                log_event(f"[MIXER] Yedek frekansla başlatıldı: {info}")
                return bool(info)
            except Exception as e2:
                log_event(f"[MIXER] Başlatma hatası: {e} | yedek: {e2}")
                return False


def stop_tts_loop():
    _tts_q_stop.set()
    clear_tts_queue()
    try:
        _tts_q.put_nowait(None)
    except Exception:
        pass
    if _tts_q_thread.is_alive():
        _tts_q_thread.join(timeout=1.5)
    if _tts_loop.is_running():
        try:
            _tts_loop.call_soon_threadsafe(_tts_loop.stop)
        except Exception:
            pass
    if _tts_thread.is_alive():
        _tts_thread.join(timeout=1.5)


def cleanup_temp_audio():
    for pattern in ("tts_*.mp3", "jarvis_gtts_*.wav"):
        for f in glob.glob(os.path.join(AUDIO_DIR, pattern)):
            try:
                os.remove(f)
            except OSError:
                pass


def get_mixer_channels_and_rate() -> Tuple[int, int]:
    if HAS_PYGAME:
        init_info = pygame.mixer.get_init()
        if init_info:
            return int(init_info[0]), int(init_info[2])
    return 22050, 2


def set_voice_by_name(choice: str) -> str:
    q = tr_lower((choice or "").strip())
    for label, v_id in VOICE_OPTIONS_TR.items():
        if q in tr_lower(label) or q in tr_lower(v_id):
            set_state("voice_tr", v_id)
            save_settings_atomic()
            return f"Türkçe ses '{label}' ({v_id}) yapıldı."
    for label, v_id in VOICE_OPTIONS_EN.items():
        if q in tr_lower(label) or q in tr_lower(v_id):
            set_state("voice_en", v_id)
            save_settings_atomic()
            return f"İngilizce ses '{label}' ({v_id}) yapıldı."
    return "Geçerli ses: ahmet, emel, andrew, ava, ryan, sonia."


def apply_voice_profile(profile_name: str) -> str:
    key = tr_lower((profile_name or "").strip())
    prof = VOICE_PROFILES.get(key)
    if not prof:
        return f"Geçerli profil: {', '.join(VOICE_PROFILES.keys())}."
    set_state("voice_profile", key)
    set_state("speech_rate_boost", int(prof["rate_boost"]))
    set_state("voice_pitch", str(prof["pitch"]))
    if prof.get("style"):
        set_state("reply_style", str(prof["style"]))
    save_settings_atomic()
    return f"Ses profili '{key}' uygulandı (Hız: {prof['rate_boost']:+d}%, Perde: {prof['pitch']})."


def _remove_file_quiet(fp: str):
    if fp and os.path.exists(fp):
        try:
            os.remove(fp)
        except OSError:
            pass


def _offline_tts_windows(text: str):
    """v35.10: stdin + UTF-8 + CREATE_NO_WINDOW ile güvenli çevrimdışı SAPI seslendirme."""
    if os.name != "nt":
        return
    clean = (text or "").replace("\r", " ").replace("\n", " ").strip()
    if not clean:
        return
    ps = (
        "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "Add-Type -AssemblyName System.Speech; "
        "$t = [Console]::In.ReadToEnd(); "
        "if ($t) { "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Volume = 100; "
        "$s.Speak($t); "
        "}"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            input=clean, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=25,
            creationflags=win_creation_flags(),
        )
        if res.returncode != 0:
            log_event(f"[TTS-OFFLINE] PowerShell SAPI çıkış={res.returncode}: {(res.stderr or '').strip()[:160]}")
    except Exception as e:
        log_event(f"[TTS-OFFLINE] SAPI hatası: {e}")


def _synth_edge_tts_sync(s_txt: str, voice: str, rate_str: str, pitch: str, fp: str) -> bool:
    last_err = None
    for use_pitch in (True, False):
        fut = None
        try:
            comm = (
                edge_tts.Communicate(s_txt, voice, rate=rate_str, pitch=pitch)
                if use_pitch else edge_tts.Communicate(s_txt, voice, rate=rate_str)
            )
            fut = asyncio.run_coroutine_threadsafe(comm.save(fp), _tts_loop)
            fut.result(timeout=12)
            if os.path.exists(fp) and os.path.getsize(fp) > 0:
                return True
            _remove_file_quiet(fp)
        except Exception as e:
            if fut is not None:
                try:
                    fut.cancel()
                except Exception:
                    pass
            _remove_file_quiet(fp)
            last_err = e
            if use_pitch:
                continue
    if last_err is not None:
        log_event(f"[TTS] edge_tts sentezi başarısız ({voice}): {last_err}")
    return False


def _pick_voice_and_rate(clean: str) -> Tuple[str, str, str, int]:
    hr = datetime.now(TR_TZ).hour
    boost = int(get_state("speech_rate_boost") or 20)
    pitch = str(get_state("voice_pitch") or "+0Hz")
    if hr >= 23 or hr < 6:
        boost = max(-15, boost - 15)
    rate_str = f"{boost:+d}%"
    lk = get_state("lang_lock") or "oto"
    if lk == "tr":
        is_en = False
    elif lk == "en":
        is_en = True
    else:
        has_tr_chars = bool(re.search(r"[çğıöşüÇĞİÖŞÜ]", clean))
        en_hits = len(re.findall(r"\b(the|is|are|you|can|what|how|with|from|this|that)\b", clean.lower()))
        is_en = (not has_tr_chars) and en_hits >= 2
    voice = (get_state("voice_en") or VOICE_EN) if is_en else (get_state("voice_tr") or VOICE_TR)
    return voice, rate_str, pitch, hr


def _play_audio_file(audio_path: str, hr: int, gen: Optional[int] = None) -> bool:
    if not audio_path or not os.path.exists(audio_path):
        return False
    if not _is_tts_gen_current(gen):
        _remove_file_quiet(audio_path)
        return True
    if not init_audio_mixer():
        log_event("[SPEAK] Mikser hazır değil -> çevrimdışı SAPI'ye düşülüyor.")
        _remove_file_quiet(audio_path)
        return False
    try:
        if _AMBIENT_CHAN is not None:
            try:
                _AMBIENT_CHAN.set_volume(0.06)
            except Exception:
                pass
        vol_now = 0.55 if (hr >= 23 or hr < 7) else 0.95
        try:
            pygame.mixer.music.set_volume(vol_now)
        except Exception:
            pass
        pygame.mixer.music.load(audio_path)
        pygame.mixer.music.play()
        tag = "WAV" if audio_path.lower().endswith(".wav") else "MP3"
        log_event(f"[SPEAK] {tag} çalınıyor: {os.path.basename(audio_path)} (vol={vol_now:.2f})")
        while pygame.mixer.music.get_busy() and get_state("running"):
            if not _is_tts_gen_current(gen):
                pygame.mixer.music.stop()
                log_event("[SPEAK] Konuşma kullanıcı/yeni istek tarafından kesildi.")
                break
            time.sleep(0.03)
        if _AMBIENT_CHAN is not None:
            try:
                _AMBIENT_CHAN.set_volume(0.22)
            except Exception:
                pass
        time.sleep(0.08)
        return True
    except Exception as e:
        log_event(f"[SPEAK] Ses çalma hatası ({os.path.basename(audio_path)}): {e}")
        return False
    finally:
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
        _remove_file_quiet(audio_path)


_play_mp3_file = _play_audio_file


def _next_tts_path(tag: str) -> str:
    return os.path.join(AUDIO_DIR, f"tts_{os.getpid()}_{int(time.time() * 1000)}_{next(_tts_counter)}_{tag}.mp3")


def speak_sentence_immediate(sentence: str, force: bool = False, gen: Optional[int] = None):
    """Tek cümleyi güvenli mikser + nesil sayacı + fallback ile seslendirir."""
    clean = format_for_natural_tts(sentence)
    if not clean or not get_state("running"):
        return
    if get_state("silent_mode") and not force:
        log_event("[SPEAK] Sessiz mod açık -> akış cümlesi atlandı.")
        return
    if not force and get_state("comm_mode") != "text_voice" and not get_state("voice_enabled"):
        log_event(f"[SPEAK] Sesli yanıt kapalı (mod={get_state('comm_mode')}) -> akış cümlesi atlandı.")
        return
    my_gen = _current_tts_gen() if gen is None else gen
    if not _is_tts_gen_current(my_gen):
        return
    with speak_lock:
        if not _is_tts_gen_current(my_gen) or not get_state("running"):
            return
        prev_live_muted = bool(get_state("live_muted"))
        live_was_active = bool(get_state("live_active"))
        if live_was_active:
            set_state("live_muted", True)
        set_state("is_speaking", True)
        try:
            voice, rate_str, pitch, hr = _pick_voice_and_rate(clean)
            fp = _next_tts_path("s")
            audio_path = ""
            if getattr(_cfg, "GEMINI_TTS_ENABLED", False):
                try:
                    from gemini_tts import synthesize_gemini_wav
                    _gwav = synthesize_gemini_wav(clean)
                    if _gwav and os.path.exists(_gwav):
                        audio_path = _gwav
                except Exception as _ge:
                    log_event(f"[GEMINI-TTS] Sentez hatası, edge-tts'e düşülüyor: {_ge}")
            if not audio_path and HAS_EDGE_TTS and _synth_edge_tts_sync(clean, voice, rate_str, pitch, fp):
                audio_path = fp
            if audio_path:
                if not _play_audio_file(audio_path, hr, gen=my_gen) and _is_tts_gen_current(my_gen):
                    _offline_tts_windows(clean)
            elif _is_tts_gen_current(my_gen):
                _offline_tts_windows(clean)
        finally:
            # Sadece nesil değişmediyse (yeni bir konuşma devralmadıysa) bayrakları temizle;
            # interrupt_speech=True durumunda bayrakların takılı kalmasını önler.
            if my_gen == _current_tts_gen() or not get_state("running"):
                set_state("is_speaking", False)
                set_state("last_speak_end", time.time())
                if live_was_active and not prev_live_muted:
                    set_state("live_muted", False)


def speak(text: str, force: bool = False):
    clean = format_for_natural_tts(text)
    if not clean or not get_state("running"):
        return
    set_state("last_reply", text)
    set_state("last_spoken_text", clean)
    log_event(f"{ASSISTANT_NAME}: {text}")

    if len(clean) > 650 or (text or "").count("\n") > 12:
        snippet = clean[:700]
        if " " in snippet:
            snippet = snippet.rsplit(" ", 1)[0]
        clean = "Detayları ekrana yazdım. Özetle: " + snippet

    # v35.10: Sessiz modda artık bip (earcon) de çalınmaz.
    if get_state("silent_mode") and not force:
        log_event("[SPEAK] Engellendi: silent_mode=True (robot_settings.json veya Sessiz düğmesi).")
        return
    if not force and get_state("comm_mode") != "text_voice" and not get_state("voice_enabled"):
        log_event(f"[SPEAK] Engellendi: comm_mode={get_state('comm_mode')}, voice_enabled={get_state('voice_enabled')}.")
        return

    clear_tts_queue()
    my_gen = _begin_tts_gen()
    with speak_lock:
        if not _is_tts_gen_current(my_gen) or not get_state("running"):
            return
        prev_live_muted = bool(get_state("live_muted"))
        live_was_active = bool(get_state("live_active"))
        if live_was_active:
            set_state("live_muted", True)
        set_state("is_speaking", True)
        futures = {}
        try:
            init_audio_mixer()
            voice, rate_str, pitch, hr = _pick_voice_and_rate(clean)
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()] or [clean]

            def synth_one(idx: int, s_txt: str) -> str:
                if not _is_tts_gen_current(my_gen) or not get_state("running"):
                    return ""
                if getattr(_cfg, "GEMINI_TTS_ENABLED", False):
                    try:
                        from gemini_tts import synthesize_gemini_wav
                        gwav = synthesize_gemini_wav(s_txt)
                        if gwav and os.path.exists(gwav):
                            return gwav
                    except Exception as _ge:
                        log_event(f"[GEMINI-TTS] speak() fallback: {_ge}")
                fp = _next_tts_path(str(idx))
                if HAS_EDGE_TTS and _synth_edge_tts_sync(s_txt, voice, rate_str, pitch, fp):
                    return fp
                return ""

            futures = {i: tts_executor.submit(synth_one, i, s) for i, s in enumerate(sents)}
            play_earcon("ok", force=force)
            for i, s_txt in enumerate(sents):
                if not _is_tts_gen_current(my_gen) or not get_state("running"):
                    for j in range(i, len(sents)):
                        f_rem = futures.get(j)
                        if f_rem is not None:
                            if not f_rem.cancel() and f_rem.done():
                                try:
                                    _remove_file_quiet(f_rem.result(timeout=0))
                                except Exception:
                                    pass
                    break
                mp3_path = ""
                try:
                    mp3_path = futures[i].result(timeout=14)
                except Exception as e:
                    log_event(f"[TTS] Cümle #{i} sentez bekleme hatası: {e}")
                    mp3_path = ""
                if not _is_tts_gen_current(my_gen) or not get_state("running"):
                    _remove_file_quiet(mp3_path)
                    break
                if not _play_audio_file(mp3_path, hr, gen=my_gen):
                    _offline_tts_windows(s_txt)
        finally:
            # Sadece nesil değişmediyse (yeni bir konuşma devralmadıysa) bayrakları temizle;
            # interrupt_speech=True durumunda bayrakların takılı kalmasını önler.
            if my_gen == _current_tts_gen() or not get_state("running"):
                set_state("is_speaking", False)
                set_state("last_speak_end", time.time())
                if live_was_active and not prev_live_muted:
                    set_state("live_muted", False)


def play_earcon(kind: str = "ok", force: bool = False):
    """v35.10: silent_mode açıkken force=True değilse bip sesi çalınmaz."""
    if get_state("silent_mode") and not force:
        return

    def _worker():
        if not init_audio_mixer():
            return
        rate, ch_cnt = get_mixer_channels_and_rate()
        freqs = {"ok": [780], "done": [660, 990], "err": [280, 220], "wake": [520, 780, 1040]}.get(kind, [720])
        buf = array.array("h")
        for f0 in freqs:
            n = int(rate * 0.06)
            for i in range(n):
                env = math.sin(math.pi * i / max(1, n - 1))
                sample = int(math.sin(2 * math.pi * f0 * i / rate) * env * 9000)
                if ch_cnt >= 2:
                    buf.append(sample)
                    buf.append(sample)
                else:
                    buf.append(sample)
            buf.extend([0] * (int(rate * 0.025) * (2 if ch_cnt >= 2 else 1)))
        try:
            snd = pygame.mixer.Sound(buffer=buf.tobytes())
            snd.set_volume(0.20)
            ch = pygame.mixer.find_channel()
            if ch:
                ch.play(snd)
        except Exception as e:
            log_event(f"[EARCON] Çalma hatası: {e}")

    threading.Thread(target=_worker, daemon=True, name="earcon").start()


def set_ambient_sound(sound_name: str, volume: float = 0.22) -> str:
    global _AMBIENT_CHAN, _AMBIENT_SND
    s = tr_lower((sound_name or "").strip()).replace(" ", "_")
    alias = {
        "yağmur": "yagmur", "rain": "yagmur",
        "şömine": "somine", "ateş": "somine", "ates": "somine",
        "kafe_uğultusu": "kafe", "cafe": "kafe",
        "beyaz_gürültü": "beyaz", "beyaz_gurultu": "beyaz", "white": "beyaz",
        "kapat": "kapali", "dur": "kapali", "durdur": "kapali", "stop": "kapali",
    }
    chosen = alias.get(s, s)
    if chosen in ("kapali", "") or chosen not in ("yagmur", "somine", "kafe", "beyaz"):
        with _AUDIO_LOCAL_LOCK:
            if _AMBIENT_CHAN is not None:
                try:
                    _AMBIENT_CHAN.stop()
                except Exception:
                    pass
            _AMBIENT_CHAN = None
            _AMBIENT_SND = None
        with telemetry_lock:
            telemetry_data["ambient_sound"] = "kapali"
        return "Ambiyans sesi kapatıldı." if chosen in ("kapali", "") else f"Geçersiz ambiyans: {sound_name}"
    if not init_audio_mixer():
        return "Ambiyans sesi için pygame/mikser gerekli."
    with _AUDIO_LOCAL_LOCK:
        rate, ch_cnt = get_mixer_channels_and_rate()
        n = rate * 3
        is_stereo = ch_cnt >= 2
        buf = array.array("h", [0] * (n * 2 if is_stereo else n))
        lp1 = 0.0
        lp2 = 0.0
        for i in range(n):
            w = random.uniform(-1.0, 1.0)
            if chosen == "yagmur":
                lp1 = 0.88 * lp1 + 0.12 * w
                drop = random.uniform(-0.35, 0.35) if random.random() < 0.004 else 0.0
                val = lp1 * 0.85 + drop
            elif chosen == "somine":
                lp1 = 0.96 * lp1 + 0.04 * w
                crackle = random.uniform(-0.9, 0.9) if random.random() < 0.0018 else 0.0
                val = lp1 * 1.1 + crackle * 0.45
            elif chosen == "kafe":
                lp1 = 0.94 * lp1 + 0.06 * w
                lp2 = 0.992 * lp2 + 0.008 * lp1
                mod = 0.65 + 0.35 * math.sin(2 * math.pi * i / (rate * 1.5))
                val = (lp1 * 0.5 + lp2 * 1.2) * mod
            else:
                lp1 = 0.65 * lp1 + 0.35 * w
                val = lp1 * 0.55
            fade = i / 600.0 if i < 600 else ((n - i) / 600.0 if i > n - 600 else 1.0)
            sample = int(max(-0.95, min(0.95, val * fade)) * 21000)
            if is_stereo:
                buf[2 * i] = sample
                buf[2 * i + 1] = sample
            else:
                buf[i] = sample
        try:
            if _AMBIENT_CHAN is not None:
                _AMBIENT_CHAN.stop()
            _AMBIENT_SND = pygame.mixer.Sound(buffer=buf.tobytes())
            _AMBIENT_SND.set_volume(max(0.05, min(0.8, float(volume))))
            _AMBIENT_CHAN = _AMBIENT_SND.play(loops=-1)
            with telemetry_lock:
                telemetry_data["ambient_sound"] = chosen
            return f"Arka plan ambiyansı açıldı: {chosen}."
        except Exception as e:
            return f"Ambiyans başlatılamadı: {e}"


def set_binaural_beats(profile: str = "alpha") -> str:
    global _BINAURAL_CHAN, _BINAURAL_SND
    profiles = {"gamma": (200.0, 240.0), "alpha": (200.0, 210.0), "theta": (180.0, 184.0)}
    p = tr_lower((profile or "").strip())
    if p in ("kapat", "dur", "stop", "kapali", "kapalı", ""):
        with _AUDIO_LOCAL_LOCK:
            if _BINAURAL_CHAN is not None:
                try:
                    _BINAURAL_CHAN.stop()
                except Exception:
                    pass
            _BINAURAL_CHAN = None
            _BINAURAL_SND = None
        with telemetry_lock:
            telemetry_data["binaural_mode"] = "kapali"
        return "Binaural Beats kapatıldı."
    if p not in profiles:
        return "Geçerli profil: gamma, alpha, theta, kapat."
    if not init_audio_mixer():
        return "Binaural için pygame/mikser gerekli."
    with _AUDIO_LOCAL_LOCK:
        rate, ch_cnt = get_mixer_channels_and_rate()
        if ch_cnt < 2:
            return "Binaural Beats için stereo ses çıkışı gerekli."
        f_l, f_r = profiles[p]
        n = rate * 2
        buf = array.array("h", [0] * (n * 2))
        for i in range(n):
            t = i / rate
            fade = min(1.0, i / 500.0, (n - i) / 500.0)
            buf[2 * i] = int(math.sin(2 * math.pi * f_l * t) * 6500 * fade)
            buf[2 * i + 1] = int(math.sin(2 * math.pi * f_r * t) * 6500 * fade)
        try:
            if _BINAURAL_CHAN is not None:
                _BINAURAL_CHAN.stop()
            _BINAURAL_SND = pygame.mixer.Sound(buffer=buf.tobytes())
            _BINAURAL_SND.set_volume(0.20)
            _BINAURAL_CHAN = _BINAURAL_SND.play(loops=-1)
            with telemetry_lock:
                telemetry_data["binaural_mode"] = p
            return f"Binaural Beats ({p.upper()}, {int(f_r - f_l)}Hz) başlatıldı."
        except Exception as e:
            return f"Binaural başlatılamadı: {e}"


class WakeWordWatcher:
    """Opsiyonel openwakeword uyandırma kelimesi dinleyicisi (thread-safe kilit yönetimi)."""

    def __init__(self, on_wake: Callable[[], None]):
        self.on_wake = on_wake
        self._stop = threading.Event()
        self._state_lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> str:
        if not HAS_OPENWAKEWORD:
            return "Uyandırma kelimesi (wake-word) için 'pip install openwakeword' gerekli."
        if not HAS_PYAUDIO:
            return "Wake-word için pyaudio gerekli."
        with self._state_lock:
            if self._thread and self._thread.is_alive():
                return "Wake-word dinleyici zaten aktif."
            self._stop.clear()
            set_state("wakeword_enabled", True)
            self._thread = threading.Thread(target=self._run, daemon=True, name="wakeword")
            self._thread.start()
        return "Wake-word dinleyici başlatıldı ('hey jarvis')."

    def stop(self) -> str:
        with self._state_lock:
            self._stop.set()
            set_state("wakeword_enabled", False)
            t = self._thread
        if t and t.is_alive() and threading.current_thread() is not t:
            t.join(timeout=1.5)
        with self._state_lock:
            if self._thread is t and (t is None or not t.is_alive()):
                self._thread = None
        return "Wake-word dinleyici durduruldu."

    def _run(self):
        pa = None
        stream = None
        try:
            import numpy as np  # type: ignore
            import pyaudio
            from openwakeword.model import Model  # type: ignore
            oww = Model(wakeword_models=["hey_jarvis"])
            pa = pyaudio.PyAudio()
            stream = pa.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=1280)
            while not self._stop.is_set() and get_state("running"):
                if get_state("live_active"):
                    time.sleep(0.2)
                    continue
                data = stream.read(1280, exception_on_overflow=False)
                if get_state("is_speaking"):
                    samples = np.frombuffer(data, dtype=np.int16)
                    rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
                    if rms > int(get_state("live_mic_threshold") or 700) * 2.2:
                        set_state("interrupt_speech", True)
                    continue
                audio_np = np.frombuffer(data, dtype=np.int16)
                preds = oww.predict(audio_np)
                if any(score > 0.65 for score in preds.values()):
                    play_earcon("wake")
                    self.on_wake()
                    time.sleep(2.0)
        except Exception as e:
            log_event(f"Wake-word hatası: {e}")
            set_state("wakeword_enabled", False)
        finally:
            if stream is not None:
                for fn in (stream.stop_stream, stream.close):
                    try:
                        fn()
                    except Exception:
                        pass
            if pa is not None:
                try:
                    pa.terminate()
                except Exception:
                    pass


# --- v35.10 Barge-in & Streaming TTS Koprusu ---
try:
    from barge_in import BargeInController as _BargeInController
    barge_in_coord = _BargeInController()
except Exception:
    barge_in_coord = None


def register_default_barge_in_callbacks() -> None:
    """TTS kuyrugunu ve ses kesme bayragini BargeInController icine kaydeder."""
    if barge_in_coord is None:
        return
    try:
        barge_in_coord.register_stop_hook(clear_tts_queue)
    except Exception:
        pass
    try:
        from streaming_tts import stop_streaming_tts
        barge_in_coord.register_stop_hook(stop_streaming_tts)
    except Exception:
        pass
    try:
        def _flag_interrupt():
            set_state("interrupt_speech", True)
        barge_in_coord.register_stop_hook(_flag_interrupt)
    except Exception:
        pass


def trigger_barge_in(reason: str = "manual") -> int:
    """Asistan konusurken tum aktif TTS/ses cikislarini aninda keser."""
    set_state("interrupt_speech", True)
    try:
        clear_tts_queue()
    except Exception:
        pass
    if barge_in_coord is not None:
        try:
            return int(barge_in_coord.trigger_interrupt() or 0)
        except Exception:
            pass
    return 0


register_default_barge_in_callbacks()
