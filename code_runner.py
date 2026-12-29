# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Code Runner: AST Import Filtreli İzole Subprocess Python Çalıştırıcı (sıfır API)."""

import ast
import subprocess
import sys
from typing import Any, Dict, List, Tuple

BLOCKED_IMPORTS = {
    "os", "subprocess", "shutil", "socket", "ctypes", "winreg",
    "urllib", "http", "requests", "pathlib", "tempfile", "signal",
}
BLOCKED_CALLS = {"eval", "exec", "open", "__import__", "compile", "input"}


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="code_runner")
    except Exception:
        pass


def audit_code_ast(code: str) -> Tuple[bool, List[str]]:
    """Kodu çalıştırmadan önce AST ile tehlikeli import/çağrılara karşı tarar."""
    issues: List[str] = []
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, [f"Sözdizimi hatası (satır {exc.lineno}): {exc.msg}"]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in BLOCKED_IMPORTS:
                    issues.append(f"Yasaklı import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in BLOCKED_IMPORTS:
                issues.append(f"Yasaklı from-import: {node.module}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_CALLS:
                issues.append(f"Yasaklı fonksiyon çağrısı: {node.func.id}()")
    return len(issues) == 0, issues


def run_safe_python(code: str, timeout: int = 5) -> str:
    clean = (code or "").strip()
    if not clean:
        return "Çalıştırılacak Python kodu boş olamaz."

    safe, issues = audit_code_ast(clean)
    if not safe:
        _emit_safe("code_runner.blocked", {"issues": issues})
        return "Güvenlik engeli (AST filtresi):\n- " + "\n- ".join(issues)

    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", clean],
            capture_output=True,
            text=True,
            timeout=max(1, min(15, int(timeout))),
            encoding="utf-8",
            errors="replace",
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        _emit_safe("code_runner.executed", {"returncode": proc.returncode, "ok": proc.returncode == 0})

        if proc.returncode != 0:
            return f"Çalıştırma hatası (kod {proc.returncode}):\n{err[:600]}"
        return f"Sandbox Çıktısı:\n{out[:1000] if out else '(çıktı yok)'}"
    except subprocess.TimeoutExpired:
        return f"Zaman aşımı: Kod {timeout} saniyede tamamlanmadı ve sonlandırıldı."
    except Exception as exc:
        return f"Sandbox çalıştırma hatası: {exc}"


def format_runner_status() -> str:
    return (
        "İzole Kod Çalıştırıcı (Code Runner) Durumu:\n"
        f"- AST Yasaklı import sayısı: {len(BLOCKED_IMPORTS)}\n"
        f"- AST Yasaklı çağrı sayısı: {len(BLOCKED_CALLS)}\n"
        "- İzolasyon: python -I (izole mod) + timeout koruması"
    )


if __name__ == "__main__":
    print(format_runner_status())
    print(run_safe_python("import math\nprint('Kök 173 =', round(math.sqrt(173), 4))"))
    print(run_safe_python("import os\nprint(os.listdir('.'))"))