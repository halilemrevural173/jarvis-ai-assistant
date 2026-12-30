# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Çoklu-Ajan Beyin Koordinatörü (Analist + Planlayıcı + Uygulayıcı)."""

from typing import Any, Callable, Dict, List, Tuple


def _emit_safe(topic: str, payload: Dict[str, Any], source: str) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source=source)
    except Exception:
        pass


class AnalystAgent:
    name = "analyst"

    def inspect(self, goal: str) -> Dict[str, Any]:
        report: Dict[str, Any] = {"goal": goal, "findings": []}
        try:
            from telemetry_api import collect_telemetry
            t = collect_telemetry()
            report["telemetry"] = t
            sys_info = t.get("system", {})
            ctx_info = t.get("context", {})
            report["findings"].append(
                f"Sistem: RAM {sys_info.get('ram', '?')}, Pil {sys_info.get('battery', '?')}"
            )
            report["findings"].append(
                f"Bağlam: {ctx_info.get('title', '?')} ({ctx_info.get('category', '?')}, odak={ctx_info.get('focus_mode', '?')})"
            )
        except Exception as exc:
            report["findings"].append(f"Telemetri okunamadı: {exc}")

        if any(k in goal.lower() for k in ("kod", "proje", "hata", "mimari", "analiz")):
            try:
                from workspace_graph import analyze_workspace
                wg = analyze_workspace()
                report["workspace_errors"] = len(wg.get("syntax_errors", []))
                report["findings"].append(
                    f"Proje: {wg.get('parsed_files', 0)}/{wg.get('total_files', 0)} dosya, "
                    f"{report['workspace_errors']} sözdizimi hatası"
                )
            except Exception as exc:
                report["findings"].append(f"Proje analizi atlandı: {exc}")

        _emit_safe("swarm.analyzed", {"findings_count": len(report["findings"])}, source=self.name)
        return report


class PlannerAgent:
    name = "planner"

    def plan(self, goal: str, analysis: Dict[str, Any]) -> List[Tuple[str, Callable[[], str]]]:
        g = (goal or "").lower()
        steps: List[Tuple[str, Callable[[], str]]] = []

        if any(k in g for k in ("çalışma", "calisma", "ders", "odak", "optimize")):
            def _focus():
                from context_watcher import set_focus_mode
                return set_focus_mode(True)[1]

            def _timer():
                from timer_reminder import start_timer
                return start_timer(25 * 60, "Swarm Odak Oturumu")[1]

            steps.append(("Odak modunu aktifleştir", _focus))
            steps.append(("25 dk Pomodoro sayacı başlat", _timer))

        if any(k in g for k in ("proje", "kod", "indeks", "hata", "mimari", "analiz")):
            def _rag():
                from local_rag import index_folder
                return index_folder()[1]

            def _wg():
                from workspace_graph import format_workspace_report
                return format_workspace_report().replace("\n", " | ")

            steps.append(("Yerel RAG indeksini güncelle", _rag))
            steps.append(("Mimari & sözdizimi haritasını çıkar", _wg))

        if any(k in g for k in ("temiz", "kapat", "kapanış", "kapanis", "düzen")):
            def _focus_off():
                from context_watcher import set_focus_mode
                return set_focus_mode(False)[1]

            def _bin():
                from power_ctrl import empty_recycle_bin
                return empty_recycle_bin()[1]

            steps.append(("Odak modunu kapat", _focus_off))
            steps.append(("Geri dönüşüm kutusunu boşalt", _bin))

        if not steps:
            def _default_log():
                from note_pad import add_note
                return add_note(f"Swarm hedefi incelendi: {goal}")[1]

            steps.append(("Hedefi hızlı notlara kaydet", _default_log))

        _emit_safe("swarm.planned", {"step_count": len(steps)}, source=self.name)
        return steps


class ExecutorAgent:
    name = "executor"

    def run(self, steps: List[Tuple[str, Callable[[], str]]]) -> List[str]:
        results: List[str] = []
        for idx, (label, fn) in enumerate(steps, 1):
            try:
                out = fn()
                results.append(f"  {idx}. [OK] {label}: {out}")
                _emit_safe("swarm.step_done", {"step": label, "ok": True}, source=self.name)
            except Exception as exc:
                results.append(f"  {idx}. [HATA] {label}: {exc}")
                _emit_safe("swarm.step_done", {"step": label, "ok": False, "error": str(exc)}, source=self.name)
        return results


def run_swarm(goal: str) -> str:
    clean = (goal or "").strip()
    if not clean:
        return "Swarm için bir hedef belirtmelisin (örnek: 'swarm: projeyi analiz et')."

    _emit_safe("swarm.started", {"goal": clean}, source="coordinator")
    analyst = AnalystAgent()
    planner = PlannerAgent()
    executor = ExecutorAgent()

    analysis = analyst.inspect(clean)
    steps = planner.plan(clean, analysis)
    exec_lines = executor.run(steps)
    _emit_safe("swarm.finished", {"goal": clean, "steps": len(steps)}, source="coordinator")

    lines = [
        f"Çoklu-Ajan (Swarm) Raporu -> '{clean}'",
        "1) [Analist Bulguları]",
    ]
    for f in analysis.get("findings", []):
        lines.append(f"  - {f}")
    lines.append(f"2) [Planlayıcı] {len(steps)} adım oluşturuldu.")
    lines.append("3) [Uygulayıcı Sonuçları]")
    lines.extend(exec_lines)
    return "\n".join(lines)


if __name__ == "__main__":
    print(run_swarm("projeyi ve sistemi analiz et"))
