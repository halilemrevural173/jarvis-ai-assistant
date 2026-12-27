# -*- coding: utf-8 -*-
"""Harici MCP sunucu yapılandırmasını hızlıca doğrular."""

import json, pathlib, shutil, sys

cfg_path = pathlib.Path("mcp_servers.json")
if not cfg_path.exists():
    cfg_path = pathlib.Path("mcp_servers.example.json")

data = json.loads(cfg_path.read_text(encoding="utf-8"))
servers = data.get("mcpServers", {})
print(f"MCP Yapılandırması: {cfg_path} ({len(servers)} sunucu)")
for name, spec in servers.items():
    cmd = spec.get("command", "")
    found = bool(shutil.which(cmd)) if cmd else False
    enabled = spec.get("enabled", True)
    print(f" - {name}: aktif={enabled}, komut='{cmd}', sistemde={'VAR' if found else 'YOK'}")
sys.exit(0)
