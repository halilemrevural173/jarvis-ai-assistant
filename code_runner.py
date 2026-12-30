# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Code Runner: AST Filtreli İzole Subprocess Python Çalıştırıcı (sıfır API)."""

import ast
import os
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Tuple

MAX_CODE_LEN = 4000

BLOCKED_IMPORTS = {
    "os", "subprocess", "shutil", "socket", "ctypes", "winreg",
    "urllib", "http", "requests", "pathlib", "tempfile", "signal",
    "sys", "importlib", "builtins", "io", "codecs", "pickle", "marshal",
    "shelve", "multiprocessing", "threading", "gc", "inspect", "resource",
    "pty", "pipes", "posix", "nt", "msvcrt", "webbrowser", "ftplib",
    "smtplib", "ssl", "asyncio", "sqlite3", "xmlrpc", "runpy", "types",
    "code", "codeop",
}
BLOCKED_CALLS = {
    "eval", "exec", "open", "__import__", "compile", "input",
    "globals", "locals", "vars", "getattr", "setattr", "delattr", "breakpoint",
}
_SAFE_ENV_KEYS = ("SYSTEMROOT", "WINDIR", "PATH", "LANG", "LC_ALL")


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="code_runner")
    except Exception:
        pass


def _build_clean_env() -> Dict[str, str]:
    env = {k: os.environ[k] for k in _SAFE_ENV_KEYS if k in os.environ}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONNOUSERSITE"] = "1"
    return env


def audit_code_ast(code: str) -> Tuple[bool, List[str]]:
    """Kodu çalıştırmadan önce AST ile tehlikeli import, çağrı ve dunder erişimlerine karşı tarar."""
    issues: List[str] = []
    if len(code) > MAX_CODE_LEN:
        return False, [f"Kod uzunluğu sınırı aşıldı ({len(code)} > {MAX_CODE_LEN})."]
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
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                issues.append(f"Yasaklı özel/dunder öznitelik erişimi: .{node.attr}")
        elif isinstance(node, ast.Name):
            if node.id in BLOCKED_CALLS:
                issues.append(f"Yasaklı yerleşik isim/çağrı: {node.id}")
            elif node.id.startswith("__") and node.id.endswith("__"):
                issues.append(f"Yasaklı dunder isim: {node.id}")
    # Tekrarlanan mesajları sırayı bozmadan temizle
    dedup = list(dict.fromkeys(issues))
    return len(dedup) == 0, dedup


def run_safe_python(code: str, timeout: int = 5) -> str:
    clean = (code or "").strip()
    if not clean:
        return "Çalıştırılacak Python kodu boş olamaz."

    safe, issues = audit_code_ast(clean)
    if not safe:
        _emit_safe("code_runner.blocked", {"issues": issues})
        return "Güvenlik engeli (AST filtresi):\n- " + "\n- ".join(issues)

    try:
        eff_timeout = max(1, min(15, int(timeout)))
    except (TypeError, ValueError):
        eff_timeout = 5

    try:
        with tempfile.TemporaryDirectory(prefix="jarvis_sb_") as tmp_cwd:
            proc = subprocess.run(
                [sys.executable, "-I", "-S", "-c", clean],
                capture_output=True,
                text=True,
                timeout=eff_timeout,
                encoding="utf-8",
                errors="replace",
                env=_build_clean_env(),
                cwd=tmp_cwd,
            )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        _emit_safe("code_runner.executed", {"returncode": proc.returncode, "ok": proc.returncode == 0})

        if proc.returncode != 0:
            return f"Çalıştırma hatası (kod {proc.returncode}):\n{err[:600]}"
        return f"Sandbox Çıktısı:\n{out[:1000] if out else '(çıktı yok)'}"
    except subprocess.TimeoutExpired:
        return f"Zaman aşımı: Kod {eff_timeout} saniyede tamamlanmadı ve sonlandırıldı."
    except Exception as exc:
        return f"Sandbox çalıştırma hatası: {exc}"


def format_runner_status() -> str:
    return (
        "İzole Kod Çalıştırıcı (Code Runner) Durumu:\n"
        f"- AST Yasaklı import sayısı: {len(BLOCKED_IMPORTS)}\n"
        f"- AST Yasaklı çağrı sayısı: {len(BLOCKED_CALLS)}\n"
        f"- Maksimum kod uzunluğu: {MAX_CODE_LEN} karakter\n"
        "- İzolasyon: python -I -S + temiz env + geçici cwd + dunder engeli + timeout"
    )


if __name__ == "__main__":
    print(format_runner_status())
    print(run_safe_python("import math\nprint('Kök 173 =', round(math.sqrt(173), 4))"))
    print(run_safe_python("import os\nprint(os.listdir('.'))"))