# -*- coding: utf-8 -*-
"""Robot Core v35.10 — plugins/ Dinamik Eklenti Sistemi + MCP İstemci Köprüsü."""

import importlib.util
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from typing import Any, Callable, Dict, List, Optional

from settings import BASE_DIR, PLUGINS_DIR, log_event, tr_lower

_PLUGIN_COMMANDS: Dict[str, Callable[[str], str]] = {}
_PLUGIN_TOOLS: List[Callable] = []
_PLUGIN_META: List[Dict[str, Any]] = []

_MCP_SERVERS: Dict[str, "McpStdioClient"] = {}
_MCP_TOOLS: List[Dict[str, Any]] = []
_MCP_LOCK = threading.Lock()


def _ensure_example_plugin():
    sample_path = os.path.join(PLUGINS_DIR, "ornek_eklenti.py")
    if os.path.exists(sample_path):
        return
    code = '''# -*- coding: utf-8 -*-
"""Örnek Jarvis eklentisi — plugins/ klasörüne yeni .py dosyaları ekleyerek genişletebilirsin."""

PLUGIN_NAME = "ornek_eklenti"
PLUGIN_DESC = "Örnek /selam_eklenti komutunu ve basit bir AI aracını sağlar."


def register(ctx):
    def _selam_cmd(arg: str) -> str:
        hedef = arg.strip() or "dostum"
        return f"Eklentiden selam {hedef}! (plugins/ornek_eklenti.py)"

    ctx.register_command("selam_eklenti", _selam_cmd)
'''
    try:
        with open(sample_path, "w", encoding="utf-8") as f:
            f.write(code)
    except Exception:
        pass


class PluginContext:
    def __init__(self, plugin_name: str):
        self.plugin_name = plugin_name

    def register_command(self, cmd_name: str, handler: Callable[[str], str]):
        key = tr_lower((cmd_name or "").strip().lstrip("/"))
        if key and callable(handler):
            _PLUGIN_COMMANDS[key] = handler

    def register_tool(self, fn: Callable):
        if callable(fn):
            fn_name = getattr(fn, "__name__", "")
            if not fn_name or fn_name == "<lambda>":
                log_event(f"[PLUGIN] İsimsiz (<lambda>) araç atlandı: {self.plugin_name}")
                return
            _PLUGIN_TOOLS.append(fn)


class McpStdioClient:
    """Minimal JSON-RPC 2.0 stdio istemcisi (MCP tools/list ve tools/call)."""

    def __init__(self, name: str, command: str, args: List[str], env: Optional[Dict[str, str]] = None):
        self.name = name
        self.command = command
        self.args = args or []
        self.env = env or {}
        self.proc: Optional[subprocess.Popen] = None
        self._req_id = 0
        self._io_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._pending: Dict[int, "queue.Queue[Dict[str, Any]]"] = {}
        self._reader_thread: Optional[threading.Thread] = None

    def _start_reader_loop(self):
        def _reader():
            proc = self.proc
            if not proc or not proc.stdout:
                return
            try:
                while self.proc is proc and proc.poll() is None:
                    raw = proc.stdout.readline()
                    if not raw:
                        break
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        obj = json.loads(raw)
                    except Exception:
                        continue
                    rid = obj.get("id")
                    if rid is None:
                        continue
                    with self._pending_lock:
                        q = self._pending.get(rid)
                    if q is not None:
                        q.put(obj)
            finally:
                with self._pending_lock:
                    eof_obj = {"error": f"MCP sunucusu EOF verdi: {self.name}"}
                    for q in self._pending.values():
                        q.put(eof_obj)
                    self._pending.clear()

        th = threading.Thread(target=_reader, daemon=True, name=f"mcp-read-{self.name}")
        self._reader_thread = th
        th.start()

    def start(self, timeout: float = 8.0) -> bool:
        merged_env = os.environ.copy()
        for k, v in self.env.items():
            merged_env[str(k)] = str(v)
        resolved_cmd = shutil.which(self.command) or self.command
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            self.proc = subprocess.Popen(
                [resolved_cmd, *self.args],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=merged_env,
                creationflags=creationflags,
            )
            self._start_reader_loop()
            self.request(
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "robot_core", "version": "35.10"},
                },
                timeout=timeout,
            )
            self.notify("notifications/initialized", {})
            return True
        except Exception as exc:
            log_event(f"[MCP] Sunucu başlatılamadı ({self.name}): {exc}")
            self.stop()
            return False

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        if not self.proc or self.proc.poll() is not None or not self.proc.stdin:
            return
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        with self._io_lock:
            try:
                self.proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
                self.proc.stdin.flush()
            except Exception:
                pass

    def request(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 10.0) -> Dict[str, Any]:
        if not self.proc or self.proc.poll() is not None or not self.proc.stdin or not self.proc.stdout:
            raise RuntimeError(f"MCP sunucusu aktif değil: {self.name}")

        resp_q: "queue.Queue[Dict[str, Any]]" = queue.Queue(maxsize=1)
        with self._io_lock:
            req_id = self._next_id()
            with self._pending_lock:
                self._pending[req_id] = resp_q
            msg = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
            line_payload = json.dumps(msg, ensure_ascii=False) + "\n"
            try:
                self.proc.stdin.write(line_payload)
                self.proc.stdin.flush()
            except Exception:
                with self._pending_lock:
                    self._pending.pop(req_id, None)
                raise

        try:
            obj = resp_q.get(timeout=timeout)
        except queue.Empty as exc:
            with self._pending_lock:
                self._pending.pop(req_id, None)
            raise TimeoutError(f"MCP isteği zaman aşımına uğradı ({self.name}.{method})") from exc
        finally:
            with self._pending_lock:
                self._pending.pop(req_id, None)

        if "error" in obj:
            raise RuntimeError(str(obj["error"]))
        return obj.get("result") or {}

    def list_tools(self) -> List[Dict[str, Any]]:
        res = self.request("tools/list", {}, timeout=8.0)
        tools = res.get("tools")
        return tools if isinstance(tools, list) else []

    def call_tool(self, tool_name: str, arguments: Optional[Dict[str, Any]] = None, timeout: float = 15.0) -> str:
        res = self.request("tools/call", {"name": tool_name, "arguments": arguments or {}}, timeout=timeout)
        content = res.get("content")
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
                else:
                    parts.append(json.dumps(item, ensure_ascii=False))
            return "\n".join(p for p in parts if p).strip() or "(boş MCP yanıtı)"
        return json.dumps(res, ensure_ascii=False)

    def stop(self) -> None:
        proc = self.proc
        self.proc = None
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


def _mcp_config_path() -> str:
    env_p = os.environ.get("JARVIS_MCP_CONFIG", "").strip()
    if env_p:
        return env_p
    return os.path.join(BASE_DIR, "mcp_servers.json")


def shutdown_mcp_servers() -> None:
    with _MCP_LOCK:
        clients = list(_MCP_SERVERS.values())
        _MCP_SERVERS.clear()
        _MCP_TOOLS.clear()
    for client in clients:
        client.stop()


def load_mcp_servers() -> int:
    """mcp_servers.json içindeki stdio MCP sunucularını yükler ve araçlarını kaydeder."""
    shutdown_mcp_servers()
    cfg_path = _mcp_config_path()
    if not os.path.isfile(cfg_path):
        return 0
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        log_event(f"[MCP] Konfigürasyon okunamadı ({cfg_path}): {exc}")
        return 0

    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        return 0

    new_servers: Dict[str, McpStdioClient] = {}
    new_tools: List[Dict[str, Any]] = []
    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        if cfg.get("disabled") is True or cfg.get("enabled") is False:
            continue
        cmd = str(cfg.get("command") or "").strip()
        args = [str(a) for a in (cfg.get("args") or [])]
        env = cfg.get("env") if isinstance(cfg.get("env"), dict) else {}
        if not cmd:
            continue
        client = McpStdioClient(str(name), cmd, args, env=env)
        if not client.start():
            continue
        new_servers[str(name)] = client
        try:
            tools = client.list_tools()
        except Exception as exc:
            log_event(f"[MCP] tools/list hatası ({name}): {exc}")
            continue
        for t in tools:
            t_name = str(t.get("name") or "").strip()
            if not t_name:
                continue
            new_tools.append(
                {
                    "server": str(name),
                    "name": t_name,
                    "qualified_name": f"mcp_{name}_{t_name}",
                    "description": str(t.get("description") or ""),
                    "inputSchema": t.get("inputSchema") or {"type": "object", "properties": {}},
                }
            )

    with _MCP_LOCK:
        _MCP_SERVERS.update(new_servers)
        _MCP_TOOLS.extend(new_tools)

    loaded_tools = len(new_tools)
    if loaded_tools:
        log_event(f"[MCP] {len(new_servers)} sunucudan {loaded_tools} araç yüklendi.")
    return loaded_tools


def call_mcp_tool(server_name: str, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> str:
    with _MCP_LOCK:
        client = _MCP_SERVERS.get(server_name)
    if client is None:
        return f"MCP sunucusu bulunamadı: {server_name}"
    try:
        return client.call_tool(tool_name, arguments=arguments)
    except Exception as exc:
        return f"MCP araç hatası ({server_name}.{tool_name}): {exc}"


def get_mcp_tools() -> List[Dict[str, Any]]:
    with _MCP_LOCK:
        return list(_MCP_TOOLS)


def _mcp_cmd(arg: str) -> str:
    parts = (arg or "").strip().split(maxsplit=2)
    if not parts or parts[0] in ("list", "durum"):
        tools = get_mcp_tools()
        if not tools:
            return "Aktif MCP aracı yok (mcp_servers.json ekleyip /mcp reload dene)."
        lines = [f"- {t['qualified_name']} ({t['server']}): {t['description'] or 'Açıklama yok'}" for t in tools]
        return f"MCP Araçları ({len(tools)}):\n" + "\n".join(lines)
    if parts[0] == "reload":
        cnt = load_mcp_servers()
        return f"MCP yeniden yüklendi: {cnt} araç aktif."
    if parts[0] == "call" and len(parts) >= 2:
        target = parts[1]
        if "." not in target:
            return "Kullanım: /mcp call <sunucu>.<arac> [json_arguman]"
        srv, tool = target.split(".", 1)
        args: Dict[str, Any] = {}
        if len(parts) == 3:
            try:
                parsed = json.loads(parts[2])
                if isinstance(parsed, dict):
                    args = parsed
            except Exception as exc:
                return f"Geçersiz JSON argüman: {exc}"
        return call_mcp_tool(srv, tool, args)
    return "Kullanım: /mcp [list | reload | call <sunucu>.<arac> [json]]"


def load_plugins() -> int:
    _ensure_example_plugin()
    _PLUGIN_COMMANDS.clear()
    _PLUGIN_TOOLS.clear()
    _PLUGIN_META.clear()
    _PLUGIN_COMMANDS["mcp"] = _mcp_cmd

    loaded = 0
    if os.path.isdir(PLUGINS_DIR):
        for fn in sorted(os.listdir(PLUGINS_DIR)):
            if not fn.endswith(".py") or fn.startswith("_"):
                continue
            fp = os.path.join(PLUGINS_DIR, fn)
            mod_name = f"jarvis_plugin_{os.path.splitext(fn)[0]}"
            try:
                spec = importlib.util.spec_from_file_location(mod_name, fp)
                if spec is None or spec.loader is None:
                    continue
                mod = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = mod
                spec.loader.exec_module(mod)
                p_name = getattr(mod, "PLUGIN_NAME", os.path.splitext(fn)[0])
                p_desc = getattr(mod, "PLUGIN_DESC", "")
                ctx = PluginContext(p_name)
                if hasattr(mod, "register") and callable(mod.register):
                    mod.register(ctx)
                _PLUGIN_META.append({"file": fn, "name": p_name, "desc": p_desc})
                loaded += 1
            except Exception as e:
                log_event(f"Eklenti yükleme hatası ({fn}): {e}")

    load_mcp_servers()
    return loaded


def dispatch_plugin_command(cmd: str, arg: str):
    fn = _PLUGIN_COMMANDS.get(tr_lower(cmd))
    if not fn:
        return None
    try:
        return str(fn(arg))
    except Exception as e:
        return f"Eklenti hatası (/{cmd}): {e}"


def get_plugin_commands() -> List[str]:
    return sorted(_PLUGIN_COMMANDS.keys())


def get_plugin_tools() -> List[Callable]:
    return list(_PLUGIN_TOOLS)


def list_plugins_report() -> str:
    lines = []
    if _PLUGIN_META:
        lines.extend(
            f"- {m['name']} ({m['file']}): {m['desc'] or 'Açıklama yok'}" for m in _PLUGIN_META
        )
    mcp_tools = get_mcp_tools()
    mcp_lines = [
        f"- {t['qualified_name']} ({t['server']}): {t['description'] or 'Açıklama yok'}"
        for t in mcp_tools
    ]
    header = (
        f"Yüklü Eklentiler ({len(_PLUGIN_META)}) | MCP Araçları ({len(mcp_tools)}):"
        if (lines or mcp_lines)
        else "Yüklü eklenti yok (plugins/ klasörüne .py dosyası ekle)."
    )
    cmds = get_plugin_commands()
    out = header
    if lines:
        out += "\n" + "\n".join(lines)
    if mcp_lines:
        out += "\n" + "\n".join(mcp_lines)
    if cmds:
        out += "\nKomutlar: " + ", ".join("/" + c for c in cmds)
    return out