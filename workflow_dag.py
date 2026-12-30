# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Workflow DAG (Mini n8n): Dallanmalı IF/ELSE & Retry İş Akışı Motoru (sıfır API)."""

import datetime
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
WORKFLOW_FILE = DATA_DIR / "workflows.json"


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="workflow_dag")
    except Exception:
        pass


def _default_workflows() -> Dict[str, Any]:
    return {
        "sistem_check": {
            "description": "Korteks kontrolü -> risk yoksa kod doktoru, varsa uyarı kaydı.",
            "start": "korteks",
            "nodes": {
                "korteks": {
                    "action": "cortex_report",
                    "retry": 1,
                    "if_contains": "uyarılar",
                    "on_true": "uyari_not",
                    "on_false": "kod_doktoru",
                },
                "kod_doktoru": {
                    "action": "self_coder_scan",
                    "retry": 1,
                    "on_true": None,
                    "on_false": None,
                },
                "uyari_not": {
                    "action": "log_alert",
                    "retry": 1,
                    "on_true": None,
                    "on_false": None,
                },
            },
        }
    }


def load_workflows() -> Dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not WORKFLOW_FILE.is_file():
        data = _default_workflows()
        WORKFLOW_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data
    try:
        return json.loads(WORKFLOW_FILE.read_text(encoding="utf-8"))
    except Exception:
        return _default_workflows()


def _exec_action(action: str) -> str:
    act = (action or "").strip().lower()
    if act == "cortex_report":
        from cortex_engine import format_cortex_report
        return format_cortex_report()
    if act == "self_coder_scan":
        from self_coder import scan_all_python
        return scan_all_python()
    if act == "log_alert":
        from mem_os import write_tier
        return write_tier("working", "Workflow DAG: Korteks uyarısı yakalandı.")[1]
    return f"Bilinmeyen aksiyon: {action}"


def run_workflow(name: str = "sistem_check", max_steps: int = 10) -> str:
    wfs = load_workflows()
    wf_name = (name or "sistem_check").strip()
    if wf_name not in wfs:
        return f"İş akışı bulunamadı: '{wf_name}'. Mevcut: {', '.join(wfs.keys())}"

    wf = wfs[wf_name]
    nodes: Dict[str, Any] = wf.get("nodes", {})
    cur = wf.get("start")
    steps_log: List[str] = [f"Workflow DAG Çalıştırıldı -> '{wf_name}'"]
    _emit_safe("workflow.started", {"name": wf_name})

    step_num = 0
    while cur and cur in nodes and step_num < max_steps:
        step_num += 1
        node = nodes[cur]
        action = node.get("action", "")
        retries = max(1, int(node.get("retry", 1)))
        out = ""
        ok = False

        for attempt in range(1, retries + 1):
            try:
                out = _exec_action(action)
                ok = True
                break
            except Exception as exc:
                out = f"Hata (deneme {attempt}/{retries}): {exc}"

        short_out = out.replace("\n", " | ")[:120]
        steps_log.append(f"  {step_num}. [{'OK' if ok else 'FAIL'}] {cur} ({action}) -> {short_out}")

        cond = str(node.get("if_contains", "")).strip().lower()
        if cond:
            nxt = node.get("on_true") if cond in out.lower() else node.get("on_false")
        else:
            nxt = node.get("on_true") if ok else node.get("on_false")
        cur = nxt

    _emit_safe("workflow.finished", {"name": wf_name, "steps": step_num})
    return "\n".join(steps_log)


def format_workflow_status() -> str:
    wfs = load_workflows()
    lines = [
        "İş Akışı Motoru (Workflow DAG):",
        f"- Kayıtlı akış sayısı: {len(wfs)}",
    ]
    for k, v in wfs.items():
        lines.append(f"  * {k}: {v.get('description', '-')} ({len(v.get('nodes', {}))} düğüm)")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_workflow_status())
    print(run_workflow("sistem_check"))