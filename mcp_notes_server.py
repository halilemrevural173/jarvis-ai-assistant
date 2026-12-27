# -*- coding: utf-8 -*-
"""Saf Python çok işlevli yerel MCP sunucusu (Ders Notları + Proje Kod Okuyucu + Sistem)."""
import json
import os
import platform
import shutil
import sys
from datetime import datetime

try:
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NOTES_DIR = os.path.join(BASE_DIR, "ders_notlari")

BLOCKED_NAMES = {
    "secrets.dpapi", "auth_state.json", "auth_state.json.tmp", ".env",
    "robot_memory.db", "robot_memory.db-wal", "robot_memory.db-shm",
    "robot_settings.json", "mcp_servers.json", "robot_error.log", "jarvis.log",
}
SKIP_DIRS = {"__pycache__", ".git", ".venv", "yedekler", "voice_cache", "ekran_goruntuleri"}
READABLE_NOTE_EXTS = (".txt", ".md")
PROJECT_EXTS = (".py", ".html", ".json", ".md", ".txt")


def _send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _safe_note_path(filename: str) -> str:
    fn = os.path.basename(str(filename or "").strip())
    if not fn:
        raise ValueError("Dosya adı boş.")
    os.makedirs(NOTES_DIR, exist_ok=True)
    notes_root = os.path.realpath(NOTES_DIR)
    fp = os.path.realpath(os.path.join(notes_root, fn))
    if os.path.commonpath([notes_root, fp]) != notes_root:
        raise ValueError("Klasör dışına erişim engellendi.")
    return fp


def _safe_project_path(rel_path: str) -> str:
    raw = str(rel_path or "").strip().lstrip("/\\")
    if not raw:
        raise ValueError("Dosya yolu boş.")
    base_root = os.path.realpath(BASE_DIR)
    fp = os.path.realpath(os.path.join(base_root, raw))
    if os.path.commonpath([base_root, fp]) != base_root:
        raise ValueError("Proje klasörü dışına erişim engellendi.")
    if os.path.basename(fp).lower() in BLOCKED_NAMES:
        raise ValueError("Bu dosya güvenlik nedeniyle okunamaz.")
    return fp


TOOLS = [
    {
        "name": "list_notes",
        "description": "ders_notlari klasöründeki dosyaları boyutlarıyla listeler.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_note",
        "description": "ders_notlari içindeki bir .txt/.md dosyasını okur (offset ve limit destekli).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Dosya adı"},
                "offset": {"type": "integer", "description": "Başlangıç karakteri (varsayılan 0)"},
                "limit": {"type": "integer", "description": "Okunacak karakter sayısı (varsayılan 4000, maks 12000)"},
            },
            "required": ["filename"],
        },
    },
    {
        "name": "write_note",
        "description": "ders_notlari içine .txt veya .md notu yazar ya da sonuna ekler.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Dosya adı (ör: biyoloji_ozet.md)"},
                "content": {"type": "string", "description": "Yazılacak metin"},
                "append": {"type": "boolean", "description": "True ise sona ekler, False ise üzerine yazar"},
            },
            "required": ["filename", "content"],
        },
    },
    {
        "name": "search_notes",
        "description": "ders_notlari içindeki tüm .txt/.md dosyalarında anahtar kelime arar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Aranacak kelime veya ifade"},
                "max_hits": {"type": "integer", "description": "Maksimum sonuç sayısı (varsayılan 15)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "delete_note",
        "description": "ders_notlari içindeki belirtilen not dosyasını siler.",
        "inputSchema": {
            "type": "object",
            "properties": {"filename": {"type": "string", "description": "Silinecek dosya adı"}},
            "required": ["filename"],
        },
    },
    {
        "name": "list_project_files",
        "description": "Proje klasöründeki kod/yapılandırma dosyalarını listeler.",
        "inputSchema": {
            "type": "object",
            "properties": {"subdir": {"type": "string", "description": "Alt klasör (opsiyonel, ör: web veya plugins)"}},
        },
    },
    {
        "name": "read_project_file",
        "description": "Proje içindeki bir kaynak dosyayı satır aralığıyla okur (hassas dosyalar engelli).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Göreli dosya yolu (ör: settings.py veya web/mobile.html)"},
                "start_line": {"type": "integer", "description": "Başlangıç satırı (1-tabanlı)"},
                "end_line": {"type": "integer", "description": "Bitiş satırı (varsayılan start_line + 120)"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "system_info",
        "description": "Disk alanı, Python sürümü, işletim sistemi ve not sayısı bilgisini döndürür.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _handle_call(name, args):
    args = args or {}
    try:
        if name == "list_notes":
            os.makedirs(NOTES_DIR, exist_ok=True)
            entries = []
            for f in sorted(os.listdir(NOTES_DIR)):
                fp = os.path.join(NOTES_DIR, f)
                if os.path.isfile(fp):
                    kb = os.path.getsize(fp) / 1024.0
                    entries.append(f"- {f} ({kb:.1f} KB)")
            return "\n".join(entries) if entries else "ders_notlari klasöründe henüz not yok."

        if name == "read_note":
            fp = _safe_note_path(args.get("filename", ""))
            if not os.path.isfile(fp):
                return f"Dosya bulunamadı: {os.path.basename(fp)}"
            if not fp.lower().endswith(READABLE_NOTE_EXTS):
                return "Yalnızca .txt ve .md dosyaları okunabilir."
            offset = max(0, int(args.get("offset") or 0))
            limit = max(100, min(12000, int(args.get("limit") or 4000)))
            with open(fp, "r", encoding="utf-8", errors="replace") as f:
                data = f.read()
            chunk = data[offset: offset + limit]
            more = f"\n...[toplam {len(data)} karakter, kalan {max(0, len(data) - offset - limit)}]" if len(data) > offset + limit else ""
            return chunk + more

        if name == "write_note":
            fp = _safe_note_path(args.get("filename", ""))
            if not fp.lower().endswith(READABLE_NOTE_EXTS):
                return "Güvenlik için yalnızca .txt ve .md dosyası yazılabilir."
            content = str(args.get("content") or "")
            append = bool(args.get("append", False))
            mode = "a" if append else "w"
            with open(fp, mode, encoding="utf-8") as f:
                if append and os.path.getsize(fp) > 0:
                    f.write("\n")
                f.write(content)
            return f"Not {'eklendi' if append else 'kaydedildi'}: {os.path.basename(fp)} ({len(content)} karakter)."

        if name == "search_notes":
            query = str(args.get("query") or "").strip().lower()
            if not query:
                return "Arama sorgusu boş olamaz."
            max_hits = max(1, min(50, int(args.get("max_hits") or 15)))
            os.makedirs(NOTES_DIR, exist_ok=True)
            hits = []
            for f in sorted(os.listdir(NOTES_DIR)):
                if not f.lower().endswith(READABLE_NOTE_EXTS):
                    continue
                fp = os.path.join(NOTES_DIR, f)
                if not os.path.isfile(fp):
                    continue
                with open(fp, "r", encoding="utf-8", errors="replace") as fh:
                    for idx, line in enumerate(fh, start=1):
                        if query in line.lower():
                            hits.append(f"{f}:{idx} | {line.strip()[:160]}")
                            if len(hits) >= max_hits:
                                return "\n".join(hits)
            return "\n".join(hits) if hits else f"'{query}' için notlarda eşleşme bulunamadı."

        if name == "delete_note":
            fp = _safe_note_path(args.get("filename", ""))
            if not os.path.isfile(fp):
                return f"Silinecek dosya bulunamadı: {os.path.basename(fp)}"
            os.remove(fp)
            return f"Silindi: {os.path.basename(fp)}"

        if name == "list_project_files":
            subdir = str(args.get("subdir") or "").strip().lstrip("/\\")
            target = os.path.abspath(os.path.join(BASE_DIR, subdir)) if subdir else BASE_DIR
            if os.path.commonpath([os.path.abspath(BASE_DIR), target]) != os.path.abspath(BASE_DIR):
                return "Proje klasörü dışına çıkılamaz."
            if not os.path.isdir(target):
                return f"Klasör bulunamadı: {subdir}"
            items = []
            for entry in sorted(os.listdir(target)):
                if entry in SKIP_DIRS or entry.lower() in BLOCKED_NAMES:
                    continue
                ep = os.path.join(target, entry)
                rel = os.path.relpath(ep, BASE_DIR).replace("\\", "/")
                if os.path.isdir(ep):
                    items.append(f"[KLASÖR] {rel}/")
                elif entry.lower().endswith(PROJECT_EXTS):
                    items.append(f"{rel} ({os.path.getsize(ep) / 1024.0:.1f} KB)")
            return "\n".join(items) if items else "Listelenecek dosya yok."

        if name == "read_project_file":
            fp = _safe_project_path(args.get("path", ""))
            if not os.path.isfile(fp):
                return f"Dosya bulunamadı: {args.get('path')}"
            if not fp.lower().endswith(PROJECT_EXTS):
                return "Yalnızca metin/kod dosyaları okunabilir."
            s_line = max(1, int(args.get("start_line") or 1))
            e_line = max(s_line, min(s_line + 250, int(args.get("end_line") or (s_line + 120))))
            with open(fp, "r", encoding="utf-8", errors="replace") as f:
                all_lines = f.read().splitlines()
            total = len(all_lines)
            slice_lines = all_lines[s_line - 1: e_line]
            numbered = [f"{s_line + i}: {ln}" for i, ln in enumerate(slice_lines)]
            header = f"[{os.path.relpath(fp, BASE_DIR).replace(chr(92), '/')}] Satır {s_line}-{min(e_line, total)} / {total}"
            return header + "\n" + "\n".join(numbered)

        if name == "system_info":
            tot, _, free = shutil.disk_usage(BASE_DIR)
            note_cnt = len([f for f in os.listdir(NOTES_DIR) if os.path.isfile(os.path.join(NOTES_DIR, f))]) if os.path.isdir(NOTES_DIR) else 0
            return (
                f"Tarih: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n"
                f"Sistem: {platform.system()} {platform.release()} | Python: {platform.python_version()}\n"
                f"Disk (boş/toplam): {free / (1024**3):.1f} / {tot / (1024**3):.1f} GB\n"
                f"ders_notlari dosya sayısı: {note_cnt}"
            )

        return f"Bilinmeyen araç: {name}"
    except Exception as exc:
        return f"MCP araç hatası ({name}): {exc}"


for raw in sys.stdin:
    raw = raw.strip()
    if not raw:
        continue
    try:
        msg = json.loads(raw)
    except Exception:
        continue
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}
    if req_id is None:
        continue
    if method == "initialize":
        _send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "notes_mcp", "version": "2.0"},
            },
        })
    elif method == "tools/list":
        _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        _send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": _handle_call(params.get("name"), params.get("arguments"))}]},
        })