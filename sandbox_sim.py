# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Kuru Koşum (Dry-Run) & Senaryo Simülasyon Laboratuvarı (sıfır API)."""

from typing import Any, Dict, List


def simulate_command(command: str) -> Dict[str, Any]:
    """Komutu gerçek sisteme dokunmadan simüle eder ve risk/modül raporu çıkarır."""
    cmd = (command or "").strip()
    low = cmd.lower()
    modules: List[str] = []

    if any(k in low for k in ("odak", "çalışma", "calisma", "pomodoro", "ders")):
        modules.extend(["context_watcher", "timer_reminder"])
    if any(k in low for k in ("proje", "kod", "hata", "mimari", "indeks")):
        modules.extend(["local_rag", "workspace_graph", "self_coder"])
    if any(k in low for k in ("kapat", "sil", "çöp", "cop", "temiz")):
        modules.append("power_ctrl")
    if any(k in low for k in ("swarm", "ajan")):
        modules.extend(["agent_swarm", "event_bus", "telemetry_api"])
    if any(k in low for k in ("fare", "tıkla", "tikla", "tuş", "tus")):
        modules.append("vision_operator")
    if any(k in low for k in ("snapshot", "diff", "rollback")):
        modules.append("time_machine")
    if not modules:
        modules.append("local_router")

    policy: Dict[str, Any] = {"level": 1, "label": "Seviye 1 — Güvenli", "needs_confirm": False}
    try:
        from policy_guard import classify_action
        policy = classify_action(cmd)
    except Exception:
        pass

    return {
        "command": cmd,
        "modules": list(dict.fromkeys(modules)),
        "policy": policy,
        "dry_run": True,
    }


def format_simulation(command: str) -> str:
    rep = simulate_command(command)
    if not rep["command"]:
        return "Simüle edilecek komutu yazmalısın (örnek: 'simüle et: çöp kutusunu boşalt ve kapat')."
    lines = [
        f"Simülasyon (Dry-Run) Raporu -> '{rep['command']}'",
        f"- Tetiklenecek modüller: {', '.join(rep['modules'])}",
        f"- Güvenlik sınıfı: {rep['policy'].get('label', '-')}",
        f"- Onay gerektirir mi: {'EVET' if rep['policy'].get('needs_confirm') else 'Hayır'}",
        "- Durum: Gerçek sisteme hiçbir değişiklik uygulanmadı.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_simulation("swarm: projeyi analiz et ve çöp kutusunu temizle"))