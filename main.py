# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Modüler Giriş Noktası (PyWebView Varsayılan + --tk Fallback)."""

import sys
from datetime import datetime

from settings import (
    DB_FILE, TR_TZ, CUSTOM_GREETING, CUSTOM_GOODBYE, ENABLE_STARTUP_BRIEFING,
    hide_console_if_enabled, install_error_hooks, acquire_single_instance_mutex,
    release_single_instance_mutex, load_settings, flush_settings_now,
    cleanup_old_voice_cache, cleanup_old_backups_if_large,
    get_state, set_state, log_event, reminder_wakeup_event,
)
import security as _sec
from memory import MemoryManager, backup_database_if_changed
from rag import index_notes_folder
from plugins_mgr import load_plugins, shutdown_mcp_servers
from ai_router import ai_router, tts_executor, neuro_executor
from audio import cleanup_temp_audio, stop_tts_loop, init_audio_mixer, WakeWordWatcher
from body_bridge import robot_bridge
from live_mgr import GeminiLiveSessionManager
from services import (
    TimerAndSportsSuite, ActiveWindowMonitor, DownloadsWatcher,
    get_neuro_engine, get_auto_engine, build_unified_tools,
)
from commands import attach_wake_watcher
from oled_worker import OledController
from web_server import start_web_server
from hand_gesture import start_hand_gesture_loop, stop_hand_gesture_loop

if "--tk" in sys.argv:
    from desktop_ui import run_tkinter_bar as run_desktop_ui, stop_global_hotkey_listener
else:
    try:
        from desktop_ui_web import run_desktop_ui, stop_global_hotkey_listener
    except ImportError:
        from desktop_ui import run_tkinter_bar as run_desktop_ui, stop_global_hotkey_listener


def _run_shutdown_step(label: str, fn):
    """Tek bir kapanış adımı hata verse bile diğer adımların tamamlanmasını garanti eder."""
    try:
        fn()
    except Exception as exc:
        try:
            log_event(f"[SHUTDOWN] {label} uyarısı: {exc}")
        except Exception:
            pass


def _shutdown_executors():
    for name, ex in (("tts_executor", tts_executor), ("neuro_executor", neuro_executor)):
        def _stop_ex(pool=ex):
            try:
                pool.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                pool.shutdown(wait=False)
        _run_shutdown_step(name, _stop_ex)
    _run_shutdown_step("ai_router", lambda: ai_router.shutdown(wait=False))


def main():
    if "--oled-worker" in sys.argv:
        from oled_worker import run_oled_worker
        idx = sys.argv.index("--oled-worker")
        port = int(sys.argv[idx + 1]) if idx + 1 < len(sys.argv) and sys.argv[idx + 1].isdigit() else 8769
        run_oled_worker(port, inline=False)
        return
    if "--help" in sys.argv or "-h" in sys.argv:
        print("Kullanım: Jarvis.exe [--tk] [--tray] [--hide-console] [--self-test] [--snapshot [etiket]] [--snapshots] [--rollback [id]] [--help]")
        return
    if "--snapshots" in sys.argv:
        from snapshot_mgr import format_snapshots_report
        print(format_snapshots_report())
        return
    if "--snapshot" in sys.argv:
        from snapshot_mgr import create_snapshot
        idx = sys.argv.index("--snapshot")
        lbl = sys.argv[idx + 1] if (idx + 1 < len(sys.argv) and not sys.argv[idx + 1].startswith("-")) else "manual"
        meta = create_snapshot(label=lbl, reason="cli_manual", include_exe=("--with-exe" in sys.argv))
        print(f"[OK] Snapshot alındı: {meta['id']} ({len(meta['files'])} dosya)")
        return
    if "--rollback" in sys.argv:
        from snapshot_mgr import rollback_snapshot
        idx = sys.argv.index("--rollback")
        sid = sys.argv[idx + 1] if (idx + 1 < len(sys.argv) and not sys.argv[idx + 1].startswith("-")) else None
        ok, msg = rollback_snapshot(sid)
        print(("[OK] " if ok else "[HATA] ") + msg)
        raise SystemExit(0 if ok else 1)
    if "--self-test" in sys.argv:
        from services import run_self_test
        mem = MemoryManager(DB_FILE)
        try:
            init_audio_mixer()
            print(run_self_test(mem))
        finally:
            set_state("running", False)
            set_state("interrupt_speech", True)
            _run_shutdown_step("robot_bridge.shutdown", robot_bridge.shutdown)
            _run_shutdown_step("stop_tts_loop", stop_tts_loop)
            _shutdown_executors()
            _run_shutdown_step("memory.close", mem.close)
        return

    install_error_hooks()
    load_settings()
    if "--hide-console" in sys.argv:
        hide_console_if_enabled(force=True)
    else:
        hide_console_if_enabled(force=False)

    if not acquire_single_instance_mutex(lambda: set_state("focus_window_req", int(get_state("focus_window_req") or 0) + 1)):
        raise SystemExit(0)

    cleanup_old_voice_cache()
    cleanup_old_backups_if_large()
    try:
        from snapshot_mgr import auto_snapshot_if_updated
        auto_snapshot_if_updated()
    except Exception as _snap_err:
        log_event(f"[SNAPSHOT] Başlangıç kontrol uyarısı: {_snap_err}")
    backup_database_if_changed()

    # Ses mikserini ana thread'de güvenli şekilde başlat
    init_audio_mixer()
    log_event(
        f"[AUDIO] Başlangıç durumu -> mod={get_state('comm_mode')} | "
        f"silent_mode={get_state('silent_mode')} | voice_enabled={get_state('voice_enabled')}"
    )

    memory = MemoryManager(DB_FILE)
    if hasattr(_sec, "cleanup_expired_web_sessions"):
        _sec.cleanup_expired_web_sessions()
    if getattr(_sec, "GENERATED_WEB_PIN_NOTICE", None):
        print(
            f"[GÜVENLİK] Rastgele 6 haneli Web Panel PIN üretildi: {_sec.GENERATED_WEB_PIN_NOTICE} "
            "(diske yalnızca PBKDF2-SHA256 hash kaydedildi; sabit PIN için JARVIS_WEB_PIN kullan)."
        )
    memory.cleanup_empty_sessions(keep_current=True)
    memory.vacuum_if_needed()
    try:
        index_notes_folder(memory)
    except Exception:
        pass
    load_plugins()

    get_neuro_engine(memory)
    get_auto_engine(memory)
    suite = TimerAndSportsSuite(memory)
    live_mgr = GeminiLiveSessionManager(memory)
    tools = build_unified_tools(memory, suite, live_mgr)

    wake_watcher = WakeWordWatcher(on_wake=lambda: live_mgr.start())
    attach_wake_watcher(wake_watcher)
    ActiveWindowMonitor()
    DownloadsWatcher()

    web_srv = start_web_server(memory, suite, live_mgr, tools)
    oled_ctrl = OledController()
    oled_ctrl.start()
    start_hand_gesture_loop()

    if ENABLE_STARTUP_BRIEFING:
        now_tr = datetime.now(TR_TZ)
        tasks = memory.get_tasks()
        greet = CUSTOM_GREETING.strip() or f"Merhaba! Bugün {now_tr.strftime('%d.%m.%Y')}."
        log_event(f"{greet} Açık {len(tasks)} görevin var. Konum: {get_state('default_city')}.")

    try:
        run_desktop_ui(memory, suite, live_mgr, tools)
    finally:
        set_state("running", False)
        set_state("interrupt_speech", True)
        _run_shutdown_step("reminder_wakeup_event", reminder_wakeup_event.set)
        _run_shutdown_step("hotkey_listener", stop_global_hotkey_listener)
        _run_shutdown_step("wake_watcher.stop", wake_watcher.stop)
        _run_shutdown_step("live_mgr.stop", live_mgr.stop)
        _run_shutdown_step("suite.record_partial_pomo", suite.record_partial_pomo)
        _run_shutdown_step("oled_ctrl.stop", oled_ctrl.stop)
        _run_shutdown_step("hand_gesture.stop", stop_hand_gesture_loop)
        _run_shutdown_step("shutdown_mcp_servers", shutdown_mcp_servers)
        _run_shutdown_step("robot_bridge.stop", lambda: robot_bridge.move("stop", duration_sec=0))
        _run_shutdown_step("robot_bridge.shutdown", robot_bridge.shutdown)
        if web_srv is not None:
            _run_shutdown_step("web_srv.shutdown", web_srv.shutdown)
            _run_shutdown_step("web_srv.server_close", web_srv.server_close)
        _run_shutdown_step("stop_tts_loop", stop_tts_loop)
        _shutdown_executors()
        if CUSTOM_GOODBYE.strip():
            _run_shutdown_step("goodbye_log", lambda: log_event(CUSTOM_GOODBYE.strip()))
        _run_shutdown_step("memory.cleanup", lambda: memory.cleanup_empty_sessions(keep_current=False))
        _run_shutdown_step("memory.close", memory.close)
        _run_shutdown_step("flush_settings_now", flush_settings_now)
        _run_shutdown_step("cleanup_temp_audio", cleanup_temp_audio)
        _run_shutdown_step("release_single_instance_mutex", release_single_instance_mutex)
        _run_shutdown_step("final_log", lambda: log_event("Sistem güvenli şekilde kapatıldı."))


if __name__ == "__main__":
    main()

