# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Proje Zaman Makinesi (Snapshot / Diff / Rollback, sıfır API)."""

import datetime
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
SNAP_ROOT = BASE_DIR / "yedekler" / "time_machine"


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="time_machine")
    except Exception:
        pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _root_py_files() -> List[Path]:
    return sorted(p for p in BASE_DIR.glob("*.py") if p.is_file() and not p.name.startswith("_patch_"))


def create_snapshot(label: str = "manual") -> Tuple[bool, str]:
    clean = "".join(ch if (ch.isalnum() or ch in "-_") else "_" for ch in (label or "manual")).strip("_") or "manual"
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    snap_name = f"{stamp}_{clean}"
    snap_dir = SNAP_ROOT / snap_name
    snap_dir.mkdir(parents=True, exist_ok=True)

    manifest: Dict[str, str] = {}
    files = _root_py_files()
    for p in files:
        shutil.copy2(p, snap_dir / p.name)
        manifest[p.name] = _sha256(p)

    (snap_dir / "manifest.json").write_text(
        json.dumps({"name": snap_name, "label": label, "ts": stamp, "files": manifest}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _emit_safe("time_machine.snapshot", {"name": snap_name, "file_count": len(files)})
    return True, f"Snapshot oluşturuldu: {snap_name} ({len(files)} dosya)"


def list_snapshots() -> List[str]:
    if not SNAP_ROOT.is_dir():
        return []
    return sorted((d.name for d in SNAP_ROOT.iterdir() if d.is_dir()), reverse=True)


def _find_snapshot(query: str) -> Path:
    snaps = list_snapshots()
    q = (query or "").strip().lower()
    if not q and snaps:
        return SNAP_ROOT / snaps[0]
    for s in snaps:
        if q == s.lower() or q in s.lower():
            return SNAP_ROOT / s
    raise FileNotFoundError(f"Snapshot bulunamadı: {query}")


def diff_snapshot(query: str = "") -> str:
    try:
        snap_dir = _find_snapshot(query)
        manifest_path = snap_dir / "manifest.json"
        old_files: Dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8")).get("files", {})
    except Exception as exc:
        return f"Diff alınamadı: {exc}"

    cur_files = {p.name: _sha256(p) for p in _root_py_files()}
    added = sorted(k for k in cur_files if k not in old_files)
    removed = sorted(k for k in old_files if k not in cur_files)
    modified = sorted(k for k in cur_files if k in old_files and cur_files[k] != old_files[k])

    lines = [
        f"Zaman Makinesi Diff ({snap_dir.name} -> mevcut):",
        f"- Eklenen: {len(added)} | Silinen: {len(removed)} | Değişen: {len(modified)}",
    ]
    if added:
        lines.append("  + " + ", ".join(added[:10]))
    if removed:
        lines.append("  - " + ", ".join(removed[:10]))
    if modified:
        lines.append("  ~ " + ", ".join(modified[:10]))
    return "\n".join(lines)


def rollback_snapshot(query: str) -> Tuple[bool, str]:
    try:
        snap_dir = _find_snapshot(query)
    except Exception as exc:
        return False, str(exc)

    # Güvenlik için önce mevcut halin yedeğini al
    create_snapshot("pre_rollback")

    restored = 0
    for p in snap_dir.glob("*.py"):
        shutil.copy2(p, BASE_DIR / p.name)
        restored += 1

    _emit_safe("time_machine.rollback", {"name": snap_dir.name, "restored": restored})
    return True, f"Rollback tamamlandı: {snap_dir.name} ({restored} dosya geri yüklendi)."


def format_tm_status() -> str:
    snaps = list_snapshots()
    lines = [
        "Proje Zaman Makinesi (Time Machine):",
        f"- Kayıtlı snapshot sayısı: {len(snaps)}",
    ]
    if snaps:
        lines.append("- Son snapshot'lar:")
        for s in snaps[:5]:
            lines.append(f"  * {s}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(create_snapshot("v35_8_ilk")[1])
    print(format_tm_status())
    print(diff_snapshot(""))