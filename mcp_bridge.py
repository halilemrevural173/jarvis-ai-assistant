# -*- coding: utf-8 -*-
"""Robot Core v35.8 — MCP Bridge: Evrensel JSON-RPC / MCP Araç Sunucusu (sıfır API)."""

import json
from typing import Any, Callable, Dict, List


def _tool_registry() -> Dict[str, Dict[str, Any]]:
    return {
        "cortex_report": {
            "description": "Odak skoru, RAM, pil ve öncelikli karar raporunu getirir.",
            "fn": lambda args: __import__("cortex_engine").format_cortex_report(),
        },
        "mem_os_status": {
            "description": "Core / Working / Archival hiyerarşik hafıza durumunu getirir.",
            "fn": lambda args: __import__("mem_os").format_memos_status(),
        },
        "flight_report": {
            "description": "Kara Kutu (Flight Recorder) son trace ve performans izlerini getirir.",
            "fn": lambda args: __import__("flight_recorder").format_flight_report(),
        },
        "self_coder_scan": {
            "description": "Kök dizindeki tüm Python dosyalarında sözdizimi ve BOM taraması yapar.",
            "fn": lambda args: __import__("self_coder").scan_all_python(),
        },
        "workflow_run": {
            "description": "Kayıtlı DAG iş akışını çalıştırır (parametre: name).",
            "fn": lambda args: __import__("workflow_dag").run_workflow(str(args.get("name", "sistem_check"))),
        },
        "react_run": {
            "description": "Öz-eleştirili ReAct döngüsünü çalıştırır (parametre: goal).",
            "fn": lambda args: __import__("react_loop").run_react(str(args.get("goal", "sistem durumu"))),
        },
    }


def handle_mcp_request(req: Dict[str, Any]) -> Dict[str, Any]:
    """Basit JSON-RPC 2.0 / MCP isteğini (tools/list, tools/call) işler."""
    req_id = req.get("id", 1)
    method = str(req.get("method", ""))
    params = req.get("params") or {}
    reg = _tool_registry()

    if method == "tools/list":
        tools: List[Dict[str, Any]] = [
            {"name": name, "description": meta["description"]}
            for name, meta in reg.items()
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}

    if method == "tools/call":
        name = str(params.get("name", ""))
        args = params.get("arguments") or {}
        if name not in reg:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Bilinmeyen araç: {name}"}}
        try:
            text = str(reg[name]["fn"](args))
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": text}]}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": str(exc)}}

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Desteklenmeyen metot: {method}"}}


def format_mcp_status() -> str:
    reg = _tool_registry()
    lines = [
        "Evrensel MCP Köprüsü (MCP Bridge) Durumu:",
        f"- Dışarı açılan araç sayısı: {len(reg)} (JSON-RPC 2.0)",
    ]
    for name, meta in reg.items():
        lines.append(f"  * {name}: {meta['description']}")
    return "\n".join(lines)


def serve_stdio() -> None:
    """Standart girdi/çıktı (stdio) üzerinden canlı JSON-RPC 2.0 / MCP sunucusu çalıştırır."""
    import sys
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
            resp = handle_mcp_request(req)
        except Exception as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    print(format_mcp_status())
    print(json.dumps(handle_mcp_request({"id": 1, "method": "tools/list"}), ensure_ascii=False, indent=2))