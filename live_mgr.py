# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Gemini Live Sesli Akış Motoru (Aşama 3: _session_gen Oturum Çakışma Koruması + Yankıya Dayanıklı Barge-In + Buffer Tahliyesi)."""

import math
import time
import struct
import asyncio
import threading
import traceback
from typing import Dict, Any, List, Optional

from google import genai
from google.genai import types

from settings import (
    HAS_PYAUDIO, ASSISTANT_NAME, GEMINI_LIVE_MODELS, LIVE_AUTO_SLEEP_SECONDS,
    get_state, set_state, log_event, push_ui_alert, save_settings_atomic,
)
from ai_router import ai_router

if HAS_PYAUDIO:
    import pyaudio


class GeminiLiveSessionManager:
    def __init__(self, memory):
        self.memory = memory
        self.tools_map: Dict[str, Any] = {}
        self.thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        self._auto_sleep_triggered = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._session_gen = 0
        self._prev_comm_mode = "text_voice"

    def attach_tools(self, tools_list: list):
        self.tools_map = {
            fn.__name__: fn for fn in tools_list
            if callable(fn) and getattr(fn, "__name__", "") not in ("", "<lambda>")
        }

    def _is_session_current(self, session_gen: int) -> bool:
        with self._state_lock:
            return session_gen == self._session_gen

    def start(self) -> str:
        if not HAS_PYAUDIO:
            return "Gemini Live için pyaudio kurulu değil (pip install pyaudio)."
        keys = ai_router.get_active_keys()
        if not keys:
            return "GEMINI_API_KEYS boş! Gemini Live başlatılamadı."
        old_thread: Optional[threading.Thread] = None
        with self._state_lock:
            if get_state("live_active") and self.thread and self.thread.is_alive():
                return "Gemini Live zaten aktif."
            if self.thread and self.thread.is_alive():
                self._session_gen += 1
                self.stop_event.set()
                self._cancel_loop_tasks()
                old_thread = self.thread

        # Eski oturum hala kapanıyorsa cihaz çakışmasını önlemek için kilitsiz kısa bekle
        if old_thread is not None and old_thread.is_alive():
            old_thread.join(timeout=2.5)

        with self._state_lock:
            cur_cm = get_state("comm_mode")
            if cur_cm in ("text_text", "text_voice"):
                self._prev_comm_mode = cur_cm

            unmuted_note = ""
            if get_state("silent_mode"):
                set_state("silent_mode", False)
                save_settings_atomic()
                unmuted_note = " (Sessiz mod Live için otomatik kapatıldı.)"
                log_event("[LIVE] silent_mode=True idi -> Live ses çıkışı için otomatik False yapıldı.")

            self._session_gen += 1
            my_gen = self._session_gen
            sleep_s = int(get_state("live_sleep_sec") or LIVE_AUTO_SLEEP_SECONDS)
            self.stop_event.clear()
            self._auto_sleep_triggered = False
            set_state("comm_mode", "live")
            set_state("live_active", True)
            set_state("live_muted", False)
            set_state("interrupt_speech", False)
            set_state("is_speaking", False)
            set_state("live_last_audio_ts", time.time())
            self.thread = threading.Thread(
                target=self._run_loop, args=(keys, my_gen), daemon=True, name=f"gemini-live-g{my_gen}"
            )
            self.thread.start()
        return f"Gemini Live sesli oturumu başlatıldı ({sleep_s} sn sessizlikte otomatik uyur).{unmuted_note}"

    def _cancel_loop_tasks(self):
        with self._loop_lock:
            lp = self._loop
            if lp is not None and lp.is_running():
                def _cancel_all():
                    for t in asyncio.all_tasks(lp):
                        t.cancel()
                try:
                    lp.call_soon_threadsafe(_cancel_all)
                except Exception:
                    pass

    def _restore_prev_mode(self):
        if get_state("comm_mode") == "live":
            target_mode = self._prev_comm_mode if self._prev_comm_mode in ("text_text", "text_voice") else "text_voice"
            set_state("comm_mode", target_mode)
            set_state("voice_enabled", target_mode == "text_voice" and not bool(get_state("silent_mode")))

    def stop(self) -> str:
        with self._state_lock:
            self._session_gen += 1
            self.stop_event.set()
            self._cancel_loop_tasks()
            set_state("live_active", False)
            set_state("is_speaking", False)
            set_state("audio_level", 0.0)
            self._restore_prev_mode()
        return "Gemini Live kapatıldı."

    def _run_loop(self, api_keys: List[str], session_gen: int):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        with self._loop_lock:
            self._loop = loop
        last_err: Optional[Exception] = None
        max_reconnects = 3
        try:
            for api_key in api_keys:
                if self.stop_event.is_set() or not get_state("running") or not self._is_session_current(session_gen):
                    break
                key_fatal = False
                reconnects = 0
                while not self.stop_event.is_set() and get_state("running") and self._is_session_current(session_gen):
                    t_start = time.time()
                    try:
                        loop.run_until_complete(self._live_session(api_key, session_gen))
                        last_err = None
                        break
                    except asyncio.CancelledError:
                        last_err = None
                        break
                    except Exception as e:
                        if not self._is_session_current(session_gen):
                            last_err = None
                            break
                        last_err = e
                        err_u = str(e).upper()
                        log_event(f"[LIVE] Oturum hatası (...{api_key[-6:]}, g{session_gen}): {e}")
                        if any(tok in err_u for tok in ("429", "RESOURCE_EXHAUSTED", "QUOTA", "401", "403", "API_KEY")):
                            log_event("Gemini Live anahtar kota/yetki hatası verdi -> yedek anahtar deneniyor.")
                            key_fatal = True
                            break
                        if time.time() - t_start > 30.0:
                            reconnects = 0
                        reconnects += 1
                        is_transient = any(
                            tok in err_u for tok in (
                                "CONNECTION", "CLOSED", "TIMEOUT", "KEEPALIVE",
                                "1006", "1011", "1012", "1013", "GO_AWAY", "EOF",
                                "RESET", "BROKEN", "UNAVAILABLE", "INTERNAL", "STREAM_CLOSED",
                            )
                        )
                        if is_transient and reconnects <= max_reconnects and not self.stop_event.is_set() and self._is_session_current(session_gen):
                            wait_s = min(8.0, 2.0 ** reconnects)
                            log_event(f"[LIVE] Geçici bağlantı kopması -> {wait_s:.0f} sn sonra yeniden bağlanılıyor ({reconnects}/{max_reconnects}).")
                            if self.stop_event.wait(wait_s):
                                last_err = None
                                break
                            continue
                        log_event(f"[LIVE] Detay:\n{traceback.format_exc()[-700:]}")
                        break
                if key_fatal:
                    continue
                break

            if last_err is not None and not self.stop_event.is_set() and self._is_session_current(session_gen):
                log_event(f"Gemini Live Hatası: {last_err}")
                push_ui_alert(f"Gemini Live bağlantısı kesildi: {last_err}")
        finally:
            if self._is_session_current(session_gen) or not get_state("running"):
                with self._state_lock:
                    if session_gen == self._session_gen or not get_state("running"):
                        set_state("live_active", False)
                        set_state("is_speaking", False)
                        set_state("audio_level", 0.0)
                        self._restore_prev_mode()
                if self._auto_sleep_triggered:
                    push_ui_alert("Gemini Live sessizlik nedeniyle otomatik uyku moduna geçti.")
            with self._loop_lock:
                if self._loop is loop:
                    self._loop = None
            try:
                loop.close()
            except Exception:
                pass

    def _build_live_tools_schema(self) -> List[types.Tool]:
        return [types.Tool(function_declarations=[
            types.FunctionDeclaration(
                name="hafiza_ve_gorev",
                description="Bilgi kaydetme/silme/listeleme, görev ekleme/tamamlama, hatırlatıcı, mesaj arama, kaldığın yer ve hızlı not.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={
                    "islem": types.Schema(type=types.Type.STRING),
                    "metin": types.Schema(type=types.Type.STRING),
                    "ekstra": types.Schema(type=types.Type.STRING),
                    "dakika": types.Schema(type=types.Type.INTEGER),
                }, required=["islem"])
            ),
            types.FunctionDeclaration(
                name="pc_ve_sistem",
                description="PC uygulama/grup aç-kapat, gece modu, sahne, odak sesi, pencere, ekran, parlaklık, pano ve teşhis.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={
                    "islem": types.Schema(type=types.Type.STRING),
                    "parametre": types.Schema(type=types.Type.STRING),
                    "deger": types.Schema(type=types.Type.INTEGER),
                }, required=["islem"])
            ),
            types.FunctionDeclaration(
                name="spor_ve_hava",
                description="Hava durumu, Galatasaray fikstür/canlı skor/maç günü özeti ve Formula 1 yarışı.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={
                    "konu": types.Schema(type=types.Type.STRING),
                    "sehir": types.Schema(type=types.Type.STRING),
                }, required=["konu"])
            ),
            types.FunctionDeclaration(
                name="araclar",
                description="Hesaplama, ses seçimi/profili, dil kilidi, link özeti, kod analizi, kaynaklı web araması, RAG not arama ve yanıt stili.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={
                    "islem": types.Schema(type=types.Type.STRING),
                    "girdi": types.Schema(type=types.Type.STRING),
                }, required=["islem"])
            ),
            types.FunctionDeclaration(
                name="ders_ve_sinav",
                description="Pomodoro, kronometre, günlük plan, ekran sorusu, ders notları RAG, sınav/net/konu/hatalı soru ve SM-2 tekrar araçları.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={
                    "islem": types.Schema(type=types.Type.STRING),
                    "arg1": types.Schema(type=types.Type.STRING),
                    "arg2": types.Schema(type=types.Type.STRING),
                    "arg3": types.Schema(type=types.Type.STRING),
                    "sayi1": types.Schema(type=types.Type.INTEGER),
                    "sayi2": types.Schema(type=types.Type.INTEGER),
                }, required=["islem"])
            ),
            types.FunctionDeclaration(
                name="net_kaydet",
                description="Deneme net kaydı.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={
                    "sinav_turu": types.Schema(type=types.Type.STRING),
                    "ders": types.Schema(type=types.Type.STRING),
                    "dogru": types.Schema(type=types.Type.INTEGER),
                    "yanlis": types.Schema(type=types.Type.INTEGER),
                    "hedef_net": types.Schema(type=types.Type.NUMBER),
                }, required=["sinav_turu", "ders", "dogru", "yanlis"])
            ),
            types.FunctionDeclaration(
                name="robot_kontrol",
                description="Gövde hareketi ve OLED göz ifadesi kontrolü.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={
                    "aksiyon": types.Schema(type=types.Type.STRING),
                    "sure_sn": types.Schema(type=types.Type.NUMBER),
                    "hiz": types.Schema(type=types.Type.INTEGER),
                }, required=["aksiyon"])
            ),
        ])]

    @staticmethod
    async def _send_pcm(session, raw: bytes):
        if hasattr(session, "send_realtime_input") and hasattr(types, "Blob"):
            await session.send_realtime_input(
                audio=types.Blob(data=raw, mime_type="audio/pcm;rate=16000")
            )
        else:
            await session.send(input={"data": raw, "mime_type": "audio/pcm;rate=16000"}, end_of_turn=False)

    @staticmethod
    async def _send_tool_resp(session, fn_responses: list):
        if hasattr(session, "send_tool_response"):
            await session.send_tool_response(function_responses=fn_responses)
        else:
            await session.send(input=types.LiveClientToolResponse(function_responses=fn_responses))

    async def _live_session(self, api_key: str, session_gen: int):
        pa = None
        in_stream = None
        out_stream = None
        cli = genai.Client(api_key=api_key, http_options={"api_version": "v1alpha"})

        try:
            pa = pyaudio.PyAudio()
            try:
                in_info = pa.get_default_input_device_info()
                out_info = pa.get_default_output_device_info()
                log_event(
                    f"[LIVE] Ses cihazları -> Giriş: {in_info.get('name', '?')} | "
                    f"Çıkış: {out_info.get('name', '?')}"
                )
            except Exception as dev_err:
                log_event(f"[LIVE] Varsayılan ses cihazı bilgisi alınamadı: {dev_err}")

            in_stream = pa.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=2048)
            out_stream = pa.open(format=pyaudio.paInt16, channels=1, rate=24000, output=True, frames_per_buffer=2048)

            config = types.LiveConnectConfig(
                response_modalities=["AUDIO"],
                system_instruction=types.Content(parts=[types.Part.from_text(
                    text=f"Adın {ASSISTANT_NAME}. Doğal, rahat ve akıcı konuşan günlük/genel bir asistansın. "
                         "Türkçe yanıt ver. Görev, not, hatırlatıcı, PC/arka plan sesi, hava/GS/F1 ve istendiğinde ders/zamanlayıcı araçlarını kullan."
                )]),
                tools=self._build_live_tools_schema(),
            )
            model_id = GEMINI_LIVE_MODELS[0]
            last_ai_audio_ts = [0.0]
            speaking_started_ts = [0.0]
            logged_mic_hit = [False]
            turn_muted = [False]

            async with cli.aio.live.connect(model=model_id, config=config) as session:
                log_event(f"Gemini Live bağlandı ({model_id}, g{session_gen}).")

                async def mic_sender():
                    io_err_cnt = 0
                    while not self.stop_event.is_set() and get_state("running") and self._is_session_current(session_gen):
                        sleep_s = int(get_state("live_sleep_sec") or LIVE_AUTO_SLEEP_SECONDS)
                        if time.time() - float(get_state("live_last_audio_ts") or time.time()) > sleep_s:
                            self._auto_sleep_triggered = True
                            self.stop_event.set()
                            log_event(f"[LIVE] {sleep_s} sn sessizlik -> otomatik uyku.")
                            return
                        try:
                            raw = await asyncio.to_thread(in_stream.read, 2048, False)
                            io_err_cnt = 0
                        except OSError as io_err:
                            io_err_cnt += 1
                            log_event(f"[LIVE] Mikrofon okuma uyarısı ({io_err_cnt}/10): {io_err}")
                            if io_err_cnt >= 10:
                                raise RuntimeError(f"Mikrofon aygıtı yanıt vermiyor: {io_err}")
                            await asyncio.sleep(0.1)
                            continue
                        if not self._is_session_current(session_gen):
                            return
                        # Mute/konuşma sırasında eski tamponu boşaltarak ses patlamasını önle
                        if get_state("live_muted"):
                            set_state("audio_level", 0.0)
                            await asyncio.sleep(0.01)
                            continue
                        # Emniyet: turn_complete düşerse veya ses parçası hiç gelmezse 2.0 sn sonra kilidi aç
                        if get_state("is_speaking"):
                            ref_ts = max(last_ai_audio_ts[0], speaking_started_ts[0])
                            if ref_ts > 0 and (time.time() - ref_ts) > 2.0:
                                set_state("is_speaking", False)
                                set_state("last_speak_end", time.time())
                                speaking_started_ts[0] = 0.0
                            else:
                                set_state("audio_level", 0.0)
                                await asyncio.sleep(0.01)
                                continue
                        # Yankıya dayanıklı barge-in soğuma penceresi
                        if (time.time() - float(get_state("last_speak_end") or 0.0)) < 0.35:
                            set_state("audio_level", 0.0)
                            await asyncio.sleep(0.01)
                            continue
                        sample_cnt = len(raw) // 2
                        if sample_cnt == 0:
                            continue
                        samples = struct.unpack(f"<{sample_cnt}h", raw[:sample_cnt * 2])
                        rms = math.sqrt(sum(s * s for s in samples) / sample_cnt)
                        set_state("audio_level", min(1.0, rms / 3500.0))
                        thr = int(get_state("live_mic_threshold") or 700)
                        if rms > thr:
                            set_state("live_last_audio_ts", time.time())
                            if not logged_mic_hit[0]:
                                logged_mic_hit[0] = True
                                log_event(f"[LIVE] Mikrofon sesi algılandı (RMS={int(rms)}, eşik={thr}).")
                            await self._send_pcm(session, raw)
                        await asyncio.sleep(0.005)

                async def audio_receiver():
                    empty_turns = 0
                    out_err_cnt = 0
                    while not self.stop_event.is_set() and get_state("running") and self._is_session_current(session_gen):
                        turn_got_audio = False
                        turn_got_any = False
                        turn_muted[0] = False
                        async for resp in session.receive():
                            if self.stop_event.is_set() or not get_state("running") or not self._is_session_current(session_gen):
                                return
                            turn_got_any = True
                            empty_turns = 0
                            if getattr(resp, "go_away", None):
                                log_event("[LIVE] Sunucu go_away sinyali gönderdi -> yeniden bağlanılacak.")
                                raise ConnectionError("STREAM_CLOSED go_away")
                            if resp.tool_call:
                                fn_responses = []
                                for fc in (resp.tool_call.function_calls or []):
                                    target_fn = self.tools_map.get(fc.name)
                                    if target_fn:
                                        try:
                                            res_txt = await asyncio.to_thread(target_fn, **dict(fc.args or {}))
                                        except Exception as ex:
                                            res_txt = f"Araç hatası: {ex}"
                                    else:
                                        res_txt = "Bilinmeyen araç."
                                    fn_responses.append(types.FunctionResponse(
                                        id=fc.id, name=fc.name, response={"result": str(res_txt)}
                                    ))
                                if fn_responses and self._is_session_current(session_gen):
                                    await self._send_tool_resp(session, fn_responses)
                            sc = resp.server_content
                            if not sc:
                                continue
                            if getattr(sc, "interrupted", False):
                                set_state("is_speaking", False)
                                set_state("last_speak_end", time.time())
                                speaking_started_ts[0] = 0.0
                                log_event("[LIVE] Yanıt kesildi (interrupted).")
                                continue
                            if sc.model_turn:
                                if not get_state("is_speaking"):
                                    speaking_started_ts[0] = time.time()
                                    set_state("is_speaking", True)
                                if get_state("interrupt_speech"):
                                    turn_muted[0] = True
                                    set_state("interrupt_speech", False)
                                for part in (sc.model_turn.parts or []):
                                    if part.inline_data and part.inline_data.data and len(part.inline_data.data) >= 2:
                                        last_ai_audio_ts[0] = time.time()
                                        set_state("live_last_audio_ts", time.time())
                                        if not turn_got_audio:
                                            turn_got_audio = True
                                            log_event(
                                                f"[LIVE] AI ses yanıtı alınıyor "
                                                f"(silent={get_state('silent_mode')}, muted={get_state('live_muted')}, cut={turn_muted[0]})."
                                            )
                                        if not turn_muted[0] and not get_state("silent_mode") and not get_state("live_muted"):
                                            try:
                                                await asyncio.to_thread(out_stream.write, part.inline_data.data)
                                                out_err_cnt = 0
                                            except OSError as out_err:
                                                out_err_cnt += 1
                                                log_event(f"[LIVE] Hoparlör yazma hatası ({out_err_cnt}/10): {out_err}")
                                                if out_err_cnt >= 10:
                                                    raise RuntimeError(f"Hoparlör aygıtı yanıt vermiyor: {out_err}")
                            if sc.turn_complete:
                                set_state("is_speaking", False)
                                set_state("last_speak_end", time.time())
                                set_state("live_last_audio_ts", time.time())
                                speaking_started_ts[0] = 0.0
                                turn_muted[0] = False
                        if not turn_got_any:
                            empty_turns += 1
                            if empty_turns >= 3:
                                raise ConnectionError("STREAM_CLOSED: Gemini Live akışı boş yanıtla kapandı.")
                            await asyncio.sleep(0.15)
                        else:
                            await asyncio.sleep(0.01)

                t_mic = asyncio.create_task(mic_sender())
                t_rx = asyncio.create_task(audio_receiver())
                done, pending = await asyncio.wait({t_mic, t_rx}, return_when=asyncio.FIRST_COMPLETED)
                for p in pending:
                    p.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
                for d in done:
                    exc = d.exception()
                    if exc is not None:
                        raise exc
        finally:
            for st in (in_stream, out_stream):
                if st is not None:
                    for fn_name in ("stop_stream", "close"):
                        try:
                            getattr(st, fn_name)()
                        except Exception:
                            pass
            if pa is not None:
                try:
                    pa.terminate()
                except Exception:
                    pass
