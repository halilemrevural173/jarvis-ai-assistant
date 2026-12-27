# -*- coding: utf-8 -*-
import datetime, pathlib, sqlite3, zipfile

ROOT = pathlib.Path(__file__).resolve().parent
OUT_DIR = ROOT / "backups"
OUT_DIR.mkdir(exist_ok=True)
ts = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
zip_path = OUT_DIR / f"jarvis_yedek_{ts}.zip"
SKIP_DIRS = {"__pycache__", "backups", ".git", "_arsiv_yedek", "yedekler"}
SKIP_EXT = {".pyc", ".bak", ".qr_bak", ".db-wal", ".db-shm", ".log"}
SKIP_NAMES = {".env", "secrets.dpapi", "auth_state.json", "auth_state.json.tmp", "robot_settings.json", "mcp_servers.json"}

with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
    for p in ROOT.rglob("*"):
        if not p.is_file() or any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in SKIP_EXT or p.name == "robot_memory.db" or p.name in SKIP_NAMES:
            continue
        zf.write(p, p.relative_to(ROOT))
    db = ROOT / "robot_memory.db"
    if db.exists():
        tmp = OUT_DIR / "_tmp_mem.db"
        src, dst = sqlite3.connect(str(db)), sqlite3.connect(str(tmp))
        src.backup(dst)
        src.close(); dst.close()
        zf.write(tmp, "robot_memory.db")
        tmp.unlink()

print(f"Yedek hazır: {zip_path} ({zip_path.stat().st_size // 1024} KB)")
