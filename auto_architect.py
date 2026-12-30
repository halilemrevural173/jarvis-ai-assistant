# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Auto Architect: Salt-okuma mimari denetim & refactor planlayıcı (sıfır API)."""

import ast
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent


def analyze_codebase(top_n: int = 8) -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    disconnected: List[str] = []

    for p in sorted(BASE_DIR.glob("*.py")):
        if p.name.startswith("_patch_") or p.name.startswith("_test_"):
            continue
        try:
            text = p.read_text(encoding="utf-8-sig", errors="replace")
        except Exception:
            continue
        lines = text.splitlines()
        line_count = len(lines)
        fn_count = 0
        try:
            tree = ast.parse(text)
            fn_count = sum(1 for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
        except Exception:
            pass

        uses_bus = "event_bus" in text
        if not uses_bus and line_count >= 120:
            disconnected.append(p.name)

        files.append({
            "name": p.name,
            "lines": line_count,
            "functions": fn_count,
            "uses_bus": uses_bus,
        })

    files.sort(key=lambda x: x["lines"], reverse=True)
    return {
        "total_files": len(files),
        "largest": files[:max(1, top_n)],
        "disconnected": disconnected[:12],
    }


def plan_split(filename: str = "services.py") -> str:
    """Hedef dosyayı değiştirmeden, fonksiyon gruplarına göre güvenli bölme planı çıkarır."""
    target = BASE_DIR / (filename or "services.py").strip()
    if not target.is_file():
        return f"Dosya bulunamadı: {target.name}"

    text = target.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return f"AST okuma hatası ({target.name}): {exc}"

    funcs = [
        (n.name, n.lineno, getattr(n, "end_lineno", n.lineno))
        for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]

    groups: Dict[str, List[str]] = {}
    for name, s, e in funcs:
        prefix = name.split("_", 1)[0] if "_" in name else "genel"
        groups.setdefault(prefix, []).append(f"{name} ({e - s + 1} satır)")

    top_groups = sorted(groups.items(), key=lambda kv: len(kv[1]), reverse=True)[:6]
    out = [
        f"Güvenli Bölme Planı (SALT OKUMA — dosya değiştirilmedi): {target.name} ({len(lines)} satır, {len(funcs)} top-level fonksiyon)",
        "Öneri: İşlem öncesi 'snapshot: pre_split' alınmalı.",
    ]
    for grp, items in top_groups:
        out.append(f"  * {target.stem}_{grp}.py -> {len(items)} fonksiyon (ör: {', '.join(items[:3])})")
    return "\n".join(out)


def format_architect_report() -> str:
    rep = analyze_codebase(top_n=6)
    lines = [
        f"Auto Architect Raporu (Salt Okuma — {rep['total_files']} kök modül):",
        "- En büyük modüller:",
    ]
    for f in rep["largest"]:
        bus = "bus+" if f["uses_bus"] else "bus-"
        lines.append(f"  * {f['name']}: {f['lines']} satır | {f['functions']} fonksiyon | {bus}")
    if rep["disconnected"]:
        lines.append(f"- Event Bus'a bağlı olmayan büyük modüller ({len(rep['disconnected'])}): " + ", ".join(rep["disconnected"][:6]))
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_architect_report())
    print()
    print(plan_split("services.py"))