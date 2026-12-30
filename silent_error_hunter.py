# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Silent Error Hunter: Yutulan hata (except: pass) avcısı (sıfır API)."""

import ast
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent


def scan_silent_errors(limit: int = 20) -> List[Dict[str, object]]:
    findings: List[Dict[str, object]] = []
    for p in sorted(BASE_DIR.glob("*.py")):
        if p.name.startswith("_patch_") or p.name.startswith("_test_"):
            continue
        try:
            text = p.read_text(encoding="utf-8-sig", errors="replace")
            tree = ast.parse(text)
        except Exception:
            continue

        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler):
                continue
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                exc_name = "bare except"
                if isinstance(node.type, ast.Name):
                    exc_name = node.type.id
                elif isinstance(node.type, ast.Tuple):
                    exc_name = "(" + ", ".join(
                        e.id for e in node.type.elts if isinstance(e, ast.Name)
                    ) + ")"
                findings.append({
                    "file": p.name,
                    "line": node.lineno,
                    "type": exc_name,
                })
    return findings[:max(1, limit)]


def format_hunter_report() -> str:
    hits = scan_silent_errors(limit=25)
    if not hits:
        return "Sessiz Hata Avcısı: Hiçbir dosyada yutulan 'except: pass' bloğu bulunamadı."
    lines = [
        f"Sessiz Hata Avcısı (ilk {len(hits)} bulgu):",
    ]
    for h in hits[:12]:
        lines.append(f"  * {h['file']}:{h['line']} -> except {h['type']}: pass")
    if len(hits) > 12:
        lines.append(f"  ... ve {len(hits) - 12} bulgu daha.")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_hunter_report())