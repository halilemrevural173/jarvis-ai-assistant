# -*- coding: utf-8 -*-
"""Bugün eklenen tüm yerel ekosistem modüllerinin derleme ve router entegrasyon testi."""

import py_compile

MODULES = [
    "game_launcher.py",
    "google_briefing.py",
    "media_ctrl.py",
    "sys_monitor.py",
    "clipboard_tools.py",
    "telegram_bridge.py",
    "power_ctrl.py",
    "quick_launcher.py",
    "local_router.py",
]

passed = 0
failed = 0

def check(name: str, fn):
    global passed, failed
    try:
        fn()
        print(f"[PASS] {name}")
        passed += 1
    except Exception as exc:
        print(f"[FAIL] {name}: {exc}")
        failed += 1

for m in MODULES:
    check(f"py_compile: {m}", lambda mod=m: py_compile.compile(mod, doraise=True))

def test_sys_monitor():
    from sys_monitor import format_system_report
    rep = format_system_report()
    assert "Sistem Durumu:" in rep

def test_quick_launcher():
    from quick_launcher import QUICK_FOLDERS, QUICK_APPS, QUICK_URLS
    assert len(QUICK_FOLDERS) > 0 and len(QUICK_APPS) > 0 and len(QUICK_URLS) > 0

def test_telegram_safe():
    from telegram_bridge import is_configured
    assert isinstance(is_configured(), bool)

def test_briefing_safe():
    from google_briefing import build_google_briefing_section
    assert isinstance(build_google_briefing_section(), str)

def test_router_commands():
    import local_router
    for attr in ("try_local_intent", "ask_ollama_fallback"):
        fn = getattr(local_router, attr, None)
        if callable(fn):
            r = fn("sistem durumu")
            assert r is not None and "Sistem Durumu" in r
            return
    raise AssertionError("local_router içinde bilinen yönlendirici fonksiyonu bulunamadı")

check("sys_monitor: rapor uretimi", test_sys_monitor)
check("quick_launcher: kisayol sozlukleri", test_quick_launcher)
check("telegram_bridge: guvenli pasif kontrol", test_telegram_safe)
check("google_briefing: guvenli pasif kontrol", test_briefing_safe)
check("local_router: 'sistem durumu' yonlendirmesi", test_router_commands)

print(f"\nEKOSISTEM TEST SONUCU: {passed} PASS, {failed} FAIL")
