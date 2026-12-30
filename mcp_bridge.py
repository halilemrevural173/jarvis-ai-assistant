# -*- coding: utf-8 -*-
"""Robot Core v35.10 — MCP Bridge: Evrensel JSON-RPC 2.0 / MCP Araç Sunucusu (sıfır API)."""

import json
import sys
from typing import Any, Dict, List, Optional


def _tool_registry() -> Dict[str, Dict[str, Any]]:
    return {
        "cortex_report": {
            "description": "Odak skoru, RAM, pil ve öncelikli karar raporunu getirir.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "fn": lambda args: __import__("cortex_engine").format_cortex_report(),
        },
        "mem_os_status": {
            "description": "Core / Working / Archival hiyerarşik hafıza durumunu getirir.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "fn": lambda args: __import__("mem_os").format_memos_status(),
        },
        "flight_report": {
            "description": "Kara Kutu (Flight Recorder) son trace ve performans izlerini getirir.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "fn": lambda args: __import__("flight_recorder").format_flight_report(),
        },
        "self_coder_scan": {
            "description": "Kök dizindeki tüm Python dosyalarında sözdizimi ve BOM taraması yapar.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "fn": lambda args: __import__("self_coder").scan_all_python(),
        },
        "workflow_run": {
            "description": "Kayıtlı DAG iş akışını çalıştırır (parametre: name).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "default": "sistem_check"},
                    "confirm": {"type": "boolean", "default": False},
                },
            },
            "fn": lambda args: __import__("workflow_dag").run_workflow(str(args.get("name", "sistem_check"))),
        },
        "react_run": {
            "description": "Öz-eleştirili ReAct döngüsünü çalıştırır (parametre: goal).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "goal": {"type": "string", "default": "sistem durumu"},
                    "confirm": {"type": "boolean", "default": False},
                },
            },
            "fn": lambda args: __import__("react_loop").run_react(str(args.get("goal", "sistem durumu"))),
        },
    }


def handle_mcp_request(req: Any) -> Optional[Dict[str, Any]]:
    """JSON-RPC 2.0 / MCP isteğini işler; bildirimlerde None döndürür."""
    if not isinstance(req, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Geçersiz JSON-RPC isteği."}}

    is_notification = "id" not in req
    req_id = req.get("id")
    method = str(req.get("method", ""))

    if is_notification and method.startswith("notifications/"):
        return None
    if is_notification:
        return None

    params = req.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "params bir nesne (dict) olmalı."}}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "jarvis-robot-core", "version": "v35.10"},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    reg = _tool_registry()

    if method == "tools/list":
        tools: List[Dict[str, Any]] = [
            {
                "name": name,
                "description": meta["description"],
                "inputSchema": meta["inputSchema"],
            }
            for name, meta in reg.items()
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}

    if method == "tools/call":
        name = str(params.get("name", ""))
        args = params.get("arguments")
        if args is None:
            args = {}
        elif not isinstance(args, dict):
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "arguments bir nesne (dict) olmalı."}}

        if name not in reg:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Bilinmeyen araç: {name}"}}

        # Policy Guard denetimi (kritik aksiyonlarda confirm=True zorunlu)
        try:
            from policy_guard import check_permission
            desc = f"{name} {json.dumps(args, ensure_ascii=False)}"
            dec = check_permission(desc, source="mcp_bridge")
            if dec.get("needs_confirm") and not bool(args.get("confirm")):
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32001,
                        "message": f"Onay gerekli ({dec.get('label')}): confirm=true gönderilmedi.",
                    },
                }
        except Exception:
            pass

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
        f"- Dışarı açılan araç sayısı: {len(reg)} (JSON-RPC 2.0 + Policy Guard)",
    ]
    for name, meta in reg.items():
        lines.append(f" * {name}: {meta['description']}")
    return "\n".join(lines)


def serve_stdio() -> None:
    """Standart girdi/çıktı (stdio) üzerinden canlı JSON-RPC 2.0 / MCP sunucusu çalıştırır."""
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
            resp = handle_mcp_request(req)
        except Exception as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    print(format_mcp_status())
    print(json.dumps(handle_mcp_request({"id": 1, "method": "tools/list"}), ensure_ascii=False, indent=2))