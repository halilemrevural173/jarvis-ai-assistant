# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Doc Forge: Otomatik README.md & COMMANDS.md üretici (sıfır API)."""

import ast
import re
from pathlib import Path
from typing import List, Tuple

BASE_DIR = Path(__file__).resolve().parent


def _collect_modules() -> List[Tuple[str, str]]:
    items: List[Tuple[str, str]] = []
    for p in sorted(BASE_DIR.glob("*.py")):
        if p.name.startswith("_patch_") or p.name.startswith("_test_"):
            continue
        doc = ""
        try:
            tree = ast.parse(p.read_text(encoding="utf-8-sig", errors="replace"))
            doc = (ast.get_docstring(tree) or "").splitlines()[0].strip() if ast.get_docstring(tree) else ""
        except Exception:
            doc = ""
        items.append((p.name, doc or "-"))
    return items


def _collect_router_triggers() -> List[str]:
    p = BASE_DIR / "local_router.py"
    if not p.is_file():
        return []
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    found = set()
    for m in re.findall(r't\.startswith\("([^"]+)"\)', text):
        found.add(m)
    for m in re.findall(r'"([^"]{3,28})"\s*in\s*t', text):
        if len(m) >= 4 and not m.startswith("_"):
            found.add(m)
    return sorted(found)


def generate_docs() -> str:
    mods = _collect_modules()
    triggers = _collect_router_triggers()

    readme_lines = [
        "# Jarvis AI Assistant (`robot_core` v35.10)",
        "",
        "Tamamen yerel, sıfır API zorunluluğunda çalışan modüler Python kişisel yapay zeka asistanı.",
        "",
        f"- **Kök modül sayısı:** {len(mods)}",
        f"- **Yakalanan komut tetikleyicisi:** {len(triggers)}",
        "- **Standart:** BOM'suz UTF-8, yerel SQLite/JSON, modüler mimari",
        "",
        "## Hızlı Başlatma",
        "```powershell",
        "python self_coder.py        # Genel sözdizimi ve BOM taraması",
        "python cockpit_hud.py       # Kokpit HUD v2 durum kontrolü",
        "python release_builder.py   # Temiz sürüm kontrolü",
        "```",
        "",
        "## Kök Modüller",
        "| Modül | Açıklama |",
        "| :--- | :--- |",
    ]
    for name, doc in mods:
        safe_doc = doc.replace("|", "\\|")[:110]
        readme_lines.append(f"| `{name}` | {safe_doc} |")

    (BASE_DIR / "README_AUTO.md").write_text("\n".join(readme_lines) + "\n", encoding="utf-8")

    cmd_lines = [
        "# Yerel Komut Tetikleyicileri (`COMMANDS.md`)",
        "",
        f"Toplam tespit edilen tetikleyici: **{len(triggers)}**",
        "",
    ]
    for tr in triggers:
        cmd_lines.append(f"- `{tr}`")
    (BASE_DIR / "COMMANDS.md").write_text("\n".join(cmd_lines) + "\n", encoding="utf-8")

    return f"Doc Forge tamamlandı: README_AUTO.md ({len(mods)} modül) ve COMMANDS.md ({len(triggers)} komut) üretildi."


if __name__ == "__main__":
    print(generate_docs())