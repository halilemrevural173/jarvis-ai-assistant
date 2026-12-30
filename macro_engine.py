# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Tek komutla çoklu aksiyon çalıştıran Makro / Rutin Motoru."""

from typing import Callable, Dict, List, Tuple


def _run_step(name: str, fn: Callable[[], str], results: List[str]) -> None:
    try:
        out = fn()
        results.append(f"[OK] {name}: {out}")
    except Exception as exc:
        results.append(f"[ATLANDI] {name}: {exc}")


def run_study_mode() -> str:
    """Çalışma / YKS / Kodlama modu rutinini çalıştırır."""
    res: List[str] = ["Çalışma Modu Başlatıldı:"]

    def _focus():
        from context_watcher import set_focus_mode
        _ok, msg = set_focus_mode(True)
        return msg

    def _timer():
        from timer_reminder import start_timer
        _ok, msg = start_timer(25 * 60, "Pomodoro Çalışma")
        return msg

    def _sys():
        from sys_monitor import get_system_stats
        s = get_system_stats()
        return f"RAM {s.get('ram', '?')}, Pil {s.get('battery', '?')}"

    _run_step("Odak Bekçisi", _focus, res)
    _run_step("Sayaç", _timer, res)
    _run_step("Sistem", _sys, res)
    return "\n".join(res)


def run_break_mode() -> str:
    """5 dakikalık kısa mola rutinini çalıştırır."""
    res: List[str] = ["Mola Modu Başlatıldı:"]

    def _focus_off():
        from context_watcher import set_focus_mode
        _ok, msg = set_focus_mode(False)
        return msg

    def _timer():
        from timer_reminder import start_timer
        _ok, msg = start_timer(5 * 60, "Kısa Mola")
        return msg

    _run_step("Odak Bekçisi", _focus_off, res)
    _run_step("Mola Sayacı", _timer, res)
    return "\n".join(res)


def run_game_mode() -> str:
    """Oyun modu rutinini çalıştırır."""
    res: List[str] = ["Oyun Modu Başlatıldı:"]

    def _focus_off():
        from context_watcher import set_focus_mode
        _ok, msg = set_focus_mode(False)
        return msg

    def _sys():
        from sys_monitor import get_system_stats
        s = get_system_stats()
        return f"CPU {s.get('cpu', '?')}, RAM {s.get('ram', '?')}"

    _run_step("Odak Bekçisi", _focus_off, res)
    _run_step("Sistem", _sys, res)
    return "\n".join(res)


def run_shutdown_routine(confirm_destructive: bool = False) -> str:
    """Kapanış / mola-sonu güvenlik rutinini çalıştırır (yıkıcı adım politika kontrollü)."""
    res: List[str] = ["Kapanış Rutini Çalıştırıldı:"]

    def _focus_off():
        from context_watcher import set_focus_mode
        _ok, msg = set_focus_mode(False)
        return msg

    def _bin():
        needs_confirm = True
        try:
            from policy_guard import check_permission
            dec = check_permission("empty_recycle_bin", source="macro_engine")
            needs_confirm = bool(dec.get("needs_confirm", True))
        except Exception:
            needs_confirm = True

        if needs_confirm and not confirm_destructive:
            return "ONAY GEREKLİ — politika gereği boşaltılmadı (confirm_destructive=True gerekli)."

        from power_ctrl import empty_recycle_bin
        _ok, msg = empty_recycle_bin()
        return msg

    def _lock():
        from power_ctrl import lock_screen
        _ok, msg = lock_screen()
        return msg

    _run_step("Odak Bekçisi", _focus_off, res)
    _run_step("Geri Dönüşüm", _bin, res)
    _run_step("Ekran Kilidi", _lock, res)
    return "\n".join(res)


ROUTINES: Dict[str, Callable[..., str]] = {
    "calisma": run_study_mode,
    "mola": run_break_mode,
    "oyun": run_game_mode,
    "kapanis": run_shutdown_routine,
}


def run_routine(name: str, confirm: bool = False) -> Tuple[bool, str]:
    key = (name or "").strip().lower()
    fn = ROUTINES.get(key)
    if not fn:
        return False, f"Bilinmeyen rutin: {name} (Mevcut: {', '.join(ROUTINES.keys())})"
    if key == "kapanis":
        return True, run_shutdown_routine(confirm_destructive=bool(confirm))
    return True, fn()


if __name__ == "__main__":
    print(f"[OK] macro_engine.py hazir (rutinler: {', '.join(ROUTINES.keys())}).")