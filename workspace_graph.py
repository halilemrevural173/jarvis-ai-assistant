# -*- coding: utf-8 -*-
"""Robot Core v35.10 — AST tabanlı Proje Mimari, Bağımlılık & Sağlık Haritacısı."""

import ast
import os
from pathlib import Path
from typing import Dict, List, Set, Tuple

BASE_DIR = Path(__file__).resolve().parent
IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}


def analyze_workspace(root_dir: Path = BASE_DIR) -> Dict:
    py_files: List[Path] = []
    for r, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        for fn in files:
            if fn.endswith(".py"):
                py_files.append(Path(r) / fn)

    local_stems: Set[str] = {p.stem for p in py_files}
    syntax_errors: List[Tuple[str, str]] = []
    stats: List[Dict] = []
    dep_counts: Dict[str, int] = {}

    total_lines = 0
    total_funcs = 0
    total_classes = 0

    for p in py_files:
        rel = str(p.relative_to(root_dir))
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
            lines = len(src.splitlines())
            tree = ast.parse(src, filename=rel)
        except SyntaxError as exc:
            syntax_errors.append((rel, f"Satır {exc.lineno}: {exc.msg}"))
            continue
        except Exception as exc:
            syntax_errors.append((rel, str(exc)))
            continue

        funcs = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
        classes = sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree))
        imports: Set[str] = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    top = a.name.split(".")[0]
                    if top in local_stems and top != p.stem:
                        imports.add(top)
            elif isinstance(n, ast.ImportFrom) and n.module:
                top = n.module.split(".")[0]
                if top in local_stems and top != p.stem:
                    imports.add(top)

        for dep in imports:
            dep_counts[dep] = dep_counts.get(dep, 0) + 1

        total_lines += lines
        total_funcs += funcs
        total_classes += classes
        stats.append({
            "file": rel,
            "lines": lines,
            "funcs": funcs,
            "classes": classes,
            "local_deps": sorted(imports),
        })

    stats.sort(key=lambda x: x["lines"], reverse=True)
    top_deps = sorted(dep_counts.items(), key=lambda x: x[1], reverse=True)[:8]

    return {
        "total_files": len(py_files),
        "parsed_files": len(stats),
        "total_lines": total_lines,
        "total_funcs": total_funcs,
        "total_classes": total_classes,
        "syntax_errors": syntax_errors,
        "largest_files": stats[:6],
        "most_imported": top_deps,
    }


def format_workspace_report() -> str:
    rep = analyze_workspace()
    lines = [
        "Proje Mimari Haritası:",
        f"- Dosya: {rep['parsed_files']}/{rep['total_files']} | Satır: {rep['total_lines']} | Fonksiyon: {rep['total_funcs']} | Sınıf: {rep['total_classes']}",
    ]
    if rep["syntax_errors"]:
        lines.append(f"- [UYARI] Sözdizimi Hatası ({len(rep['syntax_errors'])}):")
        for f, err in rep["syntax_errors"]:
            lines.append(f"    * {f} -> {err}")
    else:
        lines.append("- Sözdizimi hatası: 0 (Temiz)")

    if rep["most_imported"]:
        top_str = ", ".join(f"{k} ({v})" for k, v in rep["most_imported"])
        lines.append(f"- En çok kullanılan çekirdek modüller: {top_str}")

    if rep["largest_files"]:
        big_str = ", ".join(f"{x['file']} ({x['lines']} satır)" for x in rep["largest_files"][:4])
        lines.append(f"- En büyük dosyalar: {big_str}")

    return "\n".join(lines)


if __name__ == "__main__":
    print(format_workspace_report())
