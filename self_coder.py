# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Otonom Kod Doktoru: AST teşhisi, güvenli yedek ve Ollama yama doğrulayıcısı."""

import ast
import datetime
import json
import py_compile
import shutil
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
BACKUP_DIR = BASE_DIR / "yedekler" / "self_coder"


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="self_coder")
    except Exception:
        pass


def diagnose_file(file_path: Path) -> Dict[str, Any]:
    """Tek bir Python dosyasını sözdizimi ve basit AST kalitesi açısından teşhis eder."""
    res: Dict[str, Any] = {"file": str(file_path), "ok": True, "errors": [], "warnings": []}
    if not file_path.is_file():
        res["ok"] = False
        res["errors"].append("Dosya bulunamadı.")
        return res

    raw = file_path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        res["warnings"].append("UTF-8 BOM (U+FEFF) tespit edildi.")

    try:
        src = raw.decode("utf-8-sig", errors="replace")
        tree = ast.parse(src, filename=file_path.name)
    except SyntaxError as exc:
        res["ok"] = False
        res["errors"].append(f"SyntaxError satır {exc.lineno}: {exc.msg}")
        return res

    bare_excepts = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            bare_excepts += 1
    if bare_excepts:
        res["warnings"].append(f"{bare_excepts} adet boş 'except:' bloğu var.")

    return res


def backup_file(file_path: Path) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = BACKUP_DIR / f"{file_path.stem}_{stamp}{file_path.suffix}"
    shutil.copy2(file_path, dst)
    return dst


def strip_bom_if_needed(file_path: Path) -> Tuple[bool, str]:
    raw = file_path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        bak = backup_file(file_path)
        file_path.write_bytes(raw[3:])
        _emit_safe("self_coder.healed", {"file": file_path.name, "fix": "bom_removed"})
        return True, f"BOM temizlendi (yedek: {bak.name})."
    return False, "BOM yok."


def sandbox_compile_code(code: str) -> Tuple[bool, str]:
    """Önerilen Python kodunu geçici bir sandbox dosyasında derleyerek doğrular."""
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".py", encoding="utf-8", delete=False) as tf:
            tf.write(code)
            tmp_path = Path(tf.name)
        py_compile.compile(str(tmp_path), doraise=True)
        return True, "Sandbox py_compile başarılı."
    except Exception as exc:
        return False, f"Sandbox hatası: {exc}"
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass


def ask_ollama_patch(filename: str, error_text: str, snippet: str, model: str = "gemma3:4b") -> Tuple[bool, str]:
    """Yerel Ollama'dan hata için kısa düzeltme önerisi alır (API anahtarı gerekmez)."""
    prompt = (
        f"Dosya: {filename}\nHata: {error_text}\nKod parçası:\n{snippet}\n\n"
        "Bu hatayı en kısa şekilde nasıl düzeltirim? Yalnızca net Türkçe açıklama ve düzeltilmiş kısa kodu ver."
    )
    body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            return True, str(data.get("response", "")).strip()
    except Exception as exc:
        return False, f"Yerel Ollama ulaşılamadı ({exc}). Statik teşhis aktif."


def scan_all_python(root: Path = BASE_DIR) -> str:
    py_files = sorted(root.glob("*.py"))
    err_count = 0
    bom_count = 0
    lines: List[str] = [f"Otonom Kod Doktoru Taraması ({len(py_files)} kök modül):"]
    for p in py_files:
        d = diagnose_file(p)
        if not d["ok"]:
            err_count += 1
            lines.append(f"- [HATA] {p.name}: {'; '.join(d['errors'])}")
        for w in d["warnings"]:
            if "BOM" in w:
                bom_count += 1
                lines.append(f"- [BOM] {p.name}: {w}")
    lines.append(f"Özet: {err_count} sözdizimi hatası, {bom_count} BOM uyarısı.")
    _emit_safe("self_coder.scanned", {"files": len(py_files), "errors": err_count, "bom": bom_count})
    return "\n".join(lines)


if __name__ == "__main__":
    print(scan_all_python())