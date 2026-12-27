# -*- coding: utf-8 -*-
"""Yama Öncesi Otomatik Snapshot ve Güvenli Geri Yükleme (Rollback) Sistemi.

Jarvis.exe (veya sürüm) güncellendiğinde veritabanı açılmadan önce otomatik olarak
SQLite (WAL-duyarlı) ve çalışma zamanı yapılandırma dosyalarının anlık yedeğini alır.
"""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import settings

SNAPSHOT_DIR_NAME = "snapshots"
STATE_FILENAME = "state.json"
MANIFEST_FILENAME = "manifest.json"
DEFAULT_KEEP_COUNT = 10

TRACKED_FILES = (
    "robot_settings.json",
    "auth_state.json",
    "mcp_servers.json",
    "gs_fixtures.json",
    "notlarim.md",
    "secrets.dpapi",
    ".env",
)


def _snapshots_root(base_dir: Optional[str] = None) -> Path:
    root = Path(base_dir) if base_dir else Path(settings.BASE_DIR)
    sdir = root / SNAPSHOT_DIR_NAME
    sdir.mkdir(parents=True, exist_ok=True)
    return sdir


def _state_path(base_dir: Optional[str] = None) -> Path:
    return _snapshots_root(base_dir) / STATE_FILENAME


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    try:
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


def current_build_fingerprint() -> Dict[str, Any]:
    """Çalışan ikili/sürümün parmak izini döndürür."""
    is_frozen = bool(getattr(sys, "frozen", False))
    exe_path = Path(sys.executable) if is_frozen else None
    exe_sha = _sha256_file(exe_path) if (exe_path and exe_path.is_file()) else ""
    exe_size = exe_path.stat().st_size if (exe_path and exe_path.is_file()) else 0
    return {
        "version": str(getattr(settings, "APP_VERSION", "unknown")),
        "frozen": is_frozen,
        "exe_name": exe_path.name if exe_path else "main.py",
        "exe_size": exe_size,
        "exe_sha256": exe_sha,
    }


def _load_state(base_dir: Optional[str] = None) -> Dict[str, Any]:
    sp = _state_path(base_dir)
    if not sp.is_file():
        return {}
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_state(state: Dict[str, Any], base_dir: Optional[str] = None) -> None:
    sp = _state_path(base_dir)
    tmp = sp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, sp)


def _sqlite_integrity_ok(db_path: Path) -> bool:
    if not db_path.is_file() or db_path.stat().st_size == 0:
        return False
    conn = None
    try:
        conn = sqlite3.connect(str(db_path), timeout=5.0)
        chk = conn.execute("PRAGMA integrity_check").fetchone()
        return bool(chk and str(chk[0]).lower() == "ok")
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _backup_sqlite(src_db: Path, dst_db: Path) -> bool:
    if not src_db.is_file():
        return False
    src_conn = None
    dst_conn = None
    try:
        src_conn = sqlite3.connect(str(src_db), timeout=5.0)
        dst_conn = sqlite3.connect(str(dst_db), timeout=5.0)
        src_conn.backup(dst_conn)
        return True
    except Exception:
        return False
    finally:
        if dst_conn is not None:
            try:
                dst_conn.close()
            except Exception:
                pass
        if src_conn is not None:
            try:
                src_conn.close()
            except Exception:
                pass


def _safe_label(label: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", (label or "manual").strip()).strip("_")
    return (cleaned or "manual")[:40]


def _prune_old_snapshots(base_dir: Optional[str] = None, keep: int = DEFAULT_KEEP_COUNT) -> int:
    sroot = _snapshots_root(base_dir)
    entries = []
    for d in sroot.iterdir():
        if d.is_dir() and (d / MANIFEST_FILENAME).is_file():
            entries.append((d.stat().st_mtime, d))
    entries.sort(key=lambda x: x[0], reverse=True)
    removed = 0
    for _, old_dir in entries[max(1, keep):]:
        try:
            shutil.rmtree(old_dir, ignore_errors=True)
            removed += 1
        except Exception:
            pass
    return removed


def create_snapshot(
    label: str = "manual",
    reason: str = "",
    base_dir: Optional[str] = None,
    data_dir: Optional[str] = None,
    include_exe: bool = False,
    keep: int = DEFAULT_KEEP_COUNT,
) -> Dict[str, Any]:
    """Veritabanı ve ayar dosyalarının atomik anlık görüntüsünü (snapshot) oluşturur."""
    bdir = Path(base_dir) if base_dir else Path(settings.BASE_DIR)
    ddir = Path(data_dir) if data_dir else Path(settings.DATA_DIR)
    sroot = _snapshots_root(str(bdir))

    ts = datetime.now(settings.TR_TZ).strftime("%Y%m%d_%H%M%S")
    safe_lbl = _safe_label(label)
    snap_id = f"{ts}_{safe_lbl}"
    snap_dir = sroot / snap_id
    counter = 1
    while snap_dir.exists():
        snap_id = f"{ts}_{safe_lbl}_{counter}"
        snap_dir = sroot / snap_id
        counter += 1
    snap_dir.mkdir(parents=True, exist_ok=True)

    backed_up: List[str] = []
    db_src = ddir / "robot_memory.db"
    if not db_src.is_file():
        db_src = bdir / "robot_memory.db"
    if db_src.is_file():
        db_dst = snap_dir / "robot_memory.db"
        if _backup_sqlite(db_src, db_dst):
            backed_up.append("robot_memory.db")

    for fname in TRACKED_FILES:
        src = ddir / fname
        if not src.is_file():
            src = bdir / fname
        if src.is_file():
            try:
                shutil.copy2(src, snap_dir / fname)
                backed_up.append(fname)
            except OSError:
                pass

    if include_exe and getattr(sys, "frozen", False):
        exe_src = Path(sys.executable)
        if exe_src.is_file():
            try:
                shutil.copy2(exe_src, snap_dir / exe_src.name)
                backed_up.append(exe_src.name)
            except OSError:
                pass

    fp = current_build_fingerprint()
    manifest = {
        "id": snap_id,
        "label": safe_lbl,
        "reason": reason or safe_lbl,
        "created_at": datetime.now(settings.TR_TZ).isoformat(timespec="seconds"),
        "build": fp,
        "files": backed_up,
    }
    (snap_dir / MANIFEST_FILENAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _prune_old_snapshots(str(bdir), keep=keep)
    return manifest


def list_snapshots(base_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    sroot = _snapshots_root(base_dir)
    out: List[Dict[str, Any]] = []
    for d in sroot.iterdir():
        mf = d / MANIFEST_FILENAME
        if d.is_dir() and mf.is_file():
            try:
                data = json.loads(mf.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("id", d.name)
                    out.append(data)
            except Exception:
                continue
    out.sort(key=lambda x: str(x.get("id", "")), reverse=True)
    return out


def rollback_snapshot(
    snapshot_id: Optional[str] = None,
    base_dir: Optional[str] = None,
    data_dir: Optional[str] = None,
) -> Tuple[bool, str]:
    """Belirtilen (veya en son) snapshot'a güvenli biçimde geri döner."""
    bdir = Path(base_dir) if base_dir else Path(settings.BASE_DIR)
    ddir = Path(data_dir) if data_dir else Path(settings.DATA_DIR)
    snaps = list_snapshots(str(bdir))
    if not snaps:
        return False, "Geri yüklenecek snapshot bulunamadı."

    target_meta: Optional[Dict[str, Any]] = None
    if snapshot_id:
        for s in snaps:
            if s.get("id") == snapshot_id:
                target_meta = s
                break
        if target_meta is None:
            return False, f"Snapshot bulunamadı: {snapshot_id}"
    else:
        target_meta = snaps[0]

    snap_dir = _snapshots_root(str(bdir)) / str(target_meta["id"])
    if not snap_dir.is_dir():
        return False, f"Snapshot klasörü eksik: {target_meta['id']}"

    # Önce mevcut DB bozuk değilse snapshot'taki DB'yi doğrula
    snap_db = snap_dir / "robot_memory.db"
    if snap_db.is_file() and not _sqlite_integrity_ok(snap_db):
        return False, "Snapshot içindeki veritabanı bütünlük kontrolünden geçemedi."

    # Geri dönüş öncesi güvenlik snapshot'ı al
    safety = create_snapshot(
        label="pre_rollback",
        reason=f"rollback_to:{target_meta['id']}",
        base_dir=str(bdir),
        data_dir=str(ddir),
    )

    restored: List[str] = []
    if snap_db.is_file():
        dst_db = ddir / "robot_memory.db"
        # Eski WAL/SHM kalıntılarını temizle ki tutarsız okunmasın
        for suffix in ("-wal", "-shm"):
            side = ddir / f"robot_memory.db{suffix}"
            if side.exists():
                try:
                    side.unlink()
                except OSError:
                    pass
        if _backup_sqlite(snap_db, dst_db):
            restored.append("robot_memory.db")

    for fname in TRACKED_FILES:
        src = snap_dir / fname
        if src.is_file():
            dst = ddir / fname
            tmp = dst.with_suffix(dst.suffix + ".restore_tmp")
            try:
                shutil.copy2(src, tmp)
                os.replace(tmp, dst)
                restored.append(fname)
            except OSError:
                if tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass

    return True, (
        f"Snapshot geri yüklendi: {target_meta['id']} "
        f"({len(restored)} dosya: {', '.join(restored) or 'yok'}). "
        f"Güvenlik yedeği: {safety['id']}"
    )


def auto_snapshot_if_updated(
    base_dir: Optional[str] = None,
    data_dir: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Çalışan Jarvis.exe / sürüm önceki kayıttan farklıysa yama öncesi otomatik snapshot alır."""
    bdir = Path(base_dir) if base_dir else Path(settings.BASE_DIR)
    ddir = Path(data_dir) if data_dir else Path(settings.DATA_DIR)
    fp = current_build_fingerprint()
    prev = _load_state(str(bdir))

    prev_sha = str(prev.get("exe_sha256", ""))
    prev_ver = str(prev.get("version", ""))
    cur_sha = str(fp.get("exe_sha256", ""))
    cur_ver = str(fp.get("version", ""))

    has_existing_data = (ddir / "robot_memory.db").is_file() or (bdir / "robot_memory.db").is_file()
    changed = False
    reason = ""
    if not prev:
        if has_existing_data:
            changed = True
            reason = f"initial_baseline_{cur_ver}"
    elif (cur_sha and prev_sha and cur_sha != prev_sha) or (cur_ver != prev_ver):
        changed = True
        reason = f"patch_{prev_ver or 'unknown'}_to_{cur_ver}"

    snap_meta: Optional[Dict[str, Any]] = None
    if changed and has_existing_data:
        try:
            snap_meta = create_snapshot(
                label="pre_patch",
                reason=reason,
                base_dir=str(bdir),
                data_dir=str(ddir),
            )
            settings.log_event(f"[SNAPSHOT] Yama öncesi otomatik snapshot alındı: {snap_meta['id']} ({reason})")
        except Exception as exc:
            settings.log_event(f"[SNAPSHOT] Otomatik snapshot uyarısı: {exc}")

    try:
        _save_state(
            {
                **fp,
                "updated_at": datetime.now(settings.TR_TZ).isoformat(timespec="seconds"),
                "last_auto_snapshot": snap_meta["id"] if snap_meta else prev.get("last_auto_snapshot", ""),
            },
            base_dir=str(bdir),
        )
    except Exception:
        pass
    return snap_meta


def format_snapshots_report(base_dir: Optional[str] = None) -> str:
    snaps = list_snapshots(base_dir)
    if not snaps:
        return "Henüz kayıtlı snapshot yok. (/snapshot al <etiket>)"
    lines = [f"Snapshot Listesi ({len(snaps)} adet):"]
    for s in snaps:
        ver = (s.get("build") or {}).get("version", "?")
        fcnt = len(s.get("files") or [])
        lines.append(f"- {s['id']} | {ver} | {s.get('reason', '')} | {fcnt} dosya")
    return "\n".join(lines)
