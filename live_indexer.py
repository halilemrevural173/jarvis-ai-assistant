# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Canlı Dosya İzleyici & Otomatik RAG Senkronizasyonu (sıfır API)."""

import os
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
WATCH_EXTS = {".py", ".md", ".txt", ".json"}
IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build", "yedekler", "data"}

_WATCHING = False
_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_THREAD: Optional[threading.Thread] = None
_LAST_SNAPSHOT: Dict[str, float] = {}
_CHANGE_COUNT = 0


def _emit_safe(topic: str, payload: Dict, source: str = "live_indexer") -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source=source)
    except Exception:
        pass


def _scan_mtimes(root: Path = BASE_DIR) -> Dict[str, float]:
    snap: Dict[str, float] = {}
    for r, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith("_backup_")]
        for fn in files:
            p = Path(r) / fn
            if p.suffix.lower() not in WATCH_EXTS:
                continue
            try:
                snap[str(p)] = p.stat().st_mtime
            except Exception:
                continue
    return snap


def _watch_loop(interval_sec: float = 5.0) -> None:
    global _LAST_SNAPSHOT, _CHANGE_COUNT
    _LAST_SNAPSHOT = _scan_mtimes()
    while not _STOP_EVENT.is_set():
        _STOP_EVENT.wait(interval_sec)
        if _STOP_EVENT.is_set():
            break
        cur = _scan_mtimes()
        changed: List[str] = []
        for path_str, mtime in cur.items():
            if _LAST_SNAPSHOT.get(path_str) != mtime:
                changed.append(path_str)
        deleted = [p for p in _LAST_SNAPSHOT if p not in cur]
        if changed or deleted:
            _LAST_SNAPSHOT = cur
            _CHANGE_COUNT += len(changed) + len(deleted)
            _emit_safe(
                "workspace.changed",
                {"changed": len(changed), "deleted": len(deleted), "sample": changed[:3]},
            )
            try:
                from local_rag import index_folder
                index_folder()
                _emit_safe("rag.reindexed", {"trigger": "live_indexer", "changes": len(changed) + len(deleted)})
            except Exception:
                pass


def set_live_indexer(enabled: bool) -> Tuple[bool, str]:
    global _WATCHING, _THREAD
    with _LOCK:
        _WATCHING = bool(enabled)
    if enabled:
        _STOP_EVENT.clear()
        if _THREAD is None or not _THREAD.is_alive():
            _THREAD = threading.Thread(target=_watch_loop, daemon=True)
            _THREAD.start()
        return True, "Canlı dosya izleyici (Live Indexer) başlatıldı."
    _STOP_EVENT.set()
    return True, "Canlı dosya izleyici durduruldu."


def format_indexer_status() -> str:
    state = "açık" if _WATCHING else "kapalı"
    return (
        f"Canlı Dosya İzleyici Durumu:\n"
        f"- Durum: {state}\n"
        f"- İzlenen dosya: {len(_LAST_SNAPSHOT) or len(_scan_mtimes())}\n"
        f"- Yakalanan değişiklik: {_CHANGE_COUNT}"
    )


if __name__ == "__main__":
    print(format_indexer_status())