# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Otonom Çok Adımlı Hedef Planlayıcı Ajan (sıfır API)."""

from typing import Callable, List, Tuple


Step = Tuple[str, Callable[[], str]]


def _build_plan(goal: str) -> List[Step]:
    g = (goal or "").strip().lower()
    steps: List[Step] = []

    if any(k in g for k in ("çalışma", "calisma", "ders", "odak", "pomodoro")):
        def _s_focus():
            from context_watcher import set_focus_mode
            return set_focus_mode(True)[1]

        def _s_timer():
            from timer_reminder import start_timer
            return start_timer(25 * 60, "Otonom Çalışma")[1]

        def _s_sys():
            from sys_monitor import format_system_report
            return format_system_report().replace("\n", " | ")

        steps.extend([
            ("Odak modunu aç", _s_focus),
            ("25 dk sayaç başlat", _s_timer),
            ("Sistem durumunu kontrol et", _s_sys),
        ])

    if any(k in g for k in ("sağlık", "saglik", "kontrol", "tanı", "tani", "sistem", "durum")):
        def _s_sys2():
            from sys_monitor import format_system_report
            return format_system_report().replace("\n", " | ")

        def _s_net():
            from net_tools import format_network_report
            return format_network_report().replace("\n", " | ")

        def _s_ctx():
            from context_watcher import format_context_report
            return format_context_report().replace("\n", " | ")

        steps.extend([
            ("Sistem taraması", _s_sys2),
            ("Ağ ve ping kontrolü", _s_net),
            ("Aktif pencere bağlamı", _s_ctx),
        ])

    if any(k in g for k in ("todo", "rapor", "proje", "indeks", "ara", "kod")):
        def _s_rag_idx():
            from local_rag import index_folder
            return index_folder()[1]

        def _s_todo():
            from local_rag import search_rag
            return search_rag("TODO", limit=5).replace("\n", " | ")

        def _s_note():
            from note_pad import add_note
            return add_note(f"Otonom tarama çalıştı: {goal}")[1]

        steps.extend([
            ("Proje dosyalarını indeksle", _s_rag_idx),
            ("TODO kayıtlarını bul", _s_todo),
            ("Hızlı not defterine kaydet", _s_note),
        ])

    if any(k in g for k in ("temiz", "kapat", "kapanış", "kapanis", "düzen", "duzen")):
        def _s_focus_off():
            from context_watcher import set_focus_mode
            return set_focus_mode(False)[1]

        def _s_bin():
            from power_ctrl import empty_recycle_bin
            return empty_recycle_bin()[1]

        steps.extend([
            ("Odak modunu kapat", _s_focus_off),
            ("Geri dönüşüm kutusunu boşalt", _s_bin),
        ])

    if not steps:
        def _s_default_sys():
            from telemetry_api import collect_telemetry
            d = collect_telemetry()
            return f"Sistem: {d.get('system', {})} | Odak: {d.get('context', {}).get('focus_mode', '?')}"

        steps.append(("Genel telemetri kontrolü", _s_default_sys))

    return steps


def execute_goal(goal: str) -> str:
    clean = (goal or "").strip()
    if not clean:
        return "Planlanacak bir hedef belirtmelisin (örnek: 'planla: çalışma ortamını hazırla')."

    plan = _build_plan(clean)
    lines = [f"Otonom Plan Başlatıldı -> '{clean}' ({len(plan)} adım):"]
    for idx, (label, fn) in enumerate(plan, 1):
        try:
            out = fn()
            lines.append(f"  {idx}. [OK] {label}: {out}")
        except Exception as exc:
            lines.append(f"  {idx}. [HATA] {label}: {exc}")
    lines.append("Plan yürütme tamamlandı.")
    return "\n".join(lines)


if __name__ == "__main__":
    print(execute_goal("sistem sağlığı ve proje kontrolü"))
