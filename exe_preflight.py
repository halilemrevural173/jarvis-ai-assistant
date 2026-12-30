# -*- coding: utf-8 -*-
"""Robot Core v35.10 — EXE Preflight: PyInstaller öncesi yol, hiddenimport ve spec denetçisi (sıfır API)."""

import importlib.util
from pathlib import Path
from typing import List

BASE_DIR = Path(__file__).resolve().parent


def run_preflight(write_spec: bool = True) -> str:
    pyinstaller_ok = importlib.util.find_spec("PyInstaller") is not None
    entry = "main.py" if (BASE_DIR / "main.py").is_file() else "local_router.py"
    local_mods = [
        p.stem for p in sorted(BASE_DIR.glob("*.py"))
        if not p.name.startswith("_patch_") and not p.name.startswith("_test_")
    ]

    warnings: List[str] = []
    if not pyinstaller_ok:
        warnings.append("PyInstaller kurulu değil (kurmak için: pip install pyinstaller)")

    if write_spec:
        hidden_str = ", ".join(f'"{m}"' for m in local_mods[:120])
        spec_text = (
            "# -*- mode: python ; coding: utf-8 -*-\n"
            f"a = Analysis(['{entry}'], pathex=['.'], binaries=[], datas=[('data', 'data')], "
            f"hiddenimports=[{hidden_str}], hookspath=[], hooksconfig={{}}, runtime_hooks=[], "
            "excludes=[], noarchive=False)\n"
            "pyz = PYZ(a.pure)\n"
            "exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='Jarvis', console=True)\n"
        )
        (BASE_DIR / "jarvis.spec").write_text(spec_text, encoding="utf-8")

    lines = [
        "EXE Preflight (PyInstaller Ön-Hazırlık):",
        f"- Giriş dosyası: {entry}",
        f"- Tespit edilen kök modül (hiddenimports): {len(local_mods)}",
        f"- PyInstaller kurulu mu?: {'EVET' if pyinstaller_ok else 'HAYIR'}",
        f"- Taslak spec dosyası: {'jarvis.spec yazıldı' if write_spec else 'yazılmadı'}",
    ]
    if warnings:
        lines.append("- Uyarılar: " + " | ".join(warnings))
    return "\n".join(lines)


if __name__ == "__main__":
    print(run_preflight(write_spec=True))