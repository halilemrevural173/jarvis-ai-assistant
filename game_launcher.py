# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Steam (.acf) ve Epic Games (.item) Yerel Oyun Başlatıcı."""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def _tr_norm(text: str) -> str:
    """Türkçe karakterleri sadeleştirerek bulanık eşleşmeyi kolaylaştırır."""
    s = (text or "").strip().lower()
    table = str.maketrans("çğıöşü", "cgiosu")
    s = s.translate(table)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _parse_acf_kv(content: str) -> Dict[str, str]:
    """Steam appmanifest_*.acf (VDF) dosyasından basit key-value çiftlerini okur."""
    data: Dict[str, str] = {}
    for m in re.finditer(r'"([^"]+)"\s+"([^"]*)"', content):
        key, val = m.group(1), m.group(2)
        if key not in data:
            data[key] = val
    return data


def _find_steam_library_dirs() -> List[Path]:
    """Varsayılan Steam klasörünü ve libraryfolders.vdf içindeki ek diskleri bulur."""
    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Steam",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Steam",
        Path(r"D:\Steam"),
        Path(r"E:\Steam"),
    ]
    libs: List[Path] = []
    seen = set()

    for base in candidates:
        steamapps = base / "steamapps"
        if steamapps.is_dir():
            rp = str(steamapps.resolve()).lower()
            if rp not in seen:
                seen.add(rp)
                libs.append(steamapps)
            vdf = steamapps / "libraryfolders.vdf"
            if vdf.is_file():
                try:
                    raw = vdf.read_text(encoding="utf-8", errors="ignore")
                    for m in re.finditer(r'"path"\s+"([^"]+)"', raw):
                        extra = Path(m.group(1).replace("\\\\", "\\")) / "steamapps"
                        if extra.is_dir():
                            erp = str(extra.resolve()).lower()
                            if erp not in seen:
                                seen.add(erp)
                                libs.append(extra)
                except Exception:
                    pass
    return libs


def scan_steam_games() -> List[Dict[str, str]]:
    """Kurulu Steam oyunlarını listeler."""
    games: List[Dict[str, str]] = []
    seen_ids = set()
    for lib in _find_steam_library_dirs():
        for acf in lib.glob("appmanifest_*.acf"):
            try:
                kv = _parse_acf_kv(acf.read_text(encoding="utf-8", errors="ignore"))
                appid = kv.get("appid", "").strip()
                name = kv.get("name", "").strip()
                if not appid or not name or appid in seen_ids:
                    continue
                seen_ids.add(appid)
                games.append({
                    "platform": "steam",
                    "name": name,
                    "id": appid,
                    "uri": f"steam://rungameid/{appid}",
                })
            except Exception:
                continue
    return games


def scan_epic_games() -> List[Dict[str, str]]:
    """Kurulu Epic Games oyunlarını Manifests/*.item dosyalarından okur."""
    manifests_dir = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    if not manifests_dir.is_dir():
        return []
    games: List[Dict[str, str]] = []
    seen_names = set()
    for item_file in manifests_dir.glob("*.item"):
        try:
            data = json.loads(item_file.read_text(encoding="utf-8", errors="ignore"))
            if not isinstance(data, dict):
                continue
            name = str(data.get("DisplayName") or "").strip()
            app_name = str(data.get("AppName") or "").strip()
            if not name or not app_name or app_name in seen_names:
                continue
            seen_names.add(app_name)
            games.append({
                "platform": "epic",
                "name": name,
                "id": app_name,
                "uri": f"com.epicgames.launcher://apps/{app_name}?action=launch&silent=true",
            })
        except Exception:
            continue
    return games



def scan_shortcut_games() -> List[Dict[str, str]]:
    """Masaüstü, Başlat Menüsü .url kısayollarını ve kullanıcı Epic klasörünü tarar."""
    roots = [
        Path(os.environ.get("USERPROFILE", "")) / "OneDrive" / "Desktop",
        Path(os.environ.get("USERPROFILE", "")) / "Desktop",
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ]
    games: List[Dict[str, str]] = []
    seen = set()
    for root in roots:
        if not root.is_dir():
            continue
        for url_file in root.rglob("*.url"):
            try:
                raw = url_file.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r"URL\s*=\s*([^\r\n]+)", raw, flags=re.IGNORECASE)
                if not m:
                    continue
                uri = m.group(1).strip()
                ulow = uri.lower()
                if "epicgames.launcher://" in ulow:
                    platform = "epic"
                elif "steam://" in ulow:
                    platform = "steam"
                else:
                    continue
                name = url_file.stem.strip()
                key = (platform, _tr_norm(name))
                if not name or key in seen:
                    continue
                seen.add(key)
                games.append({
                    "platform": platform,
                    "name": name,
                    "id": uri,
                    "uri": uri,
                })
            except Exception:
                continue
    return games

def list_installed_games() -> List[Dict[str, str]]:
    """Hem Steam hem Epic Games'teki kurulu oyunları alfabetik döndürür."""
    all_games = scan_steam_games() + scan_epic_games() + scan_shortcut_games()
    dedup: List[Dict[str, str]] = []
    seen = set()
    for g in all_games:
        if g.get("id") == "228980":
            continue
        key = (g["platform"], _tr_norm(g["name"]))
        if key not in seen:
            seen.add(key)
            dedup.append(g)
    all_games = dedup
    all_games.sort(key=lambda g: g["name"].lower())
    return all_games


def find_game(query: str) -> Optional[Dict[str, str]]:
    """Oyun adına göre tam veya kısmi eşleşme bulur."""
    q = _tr_norm(query)
    if not q:
        return None
    games = list_installed_games()
    # 1) Tam eşleşme
    for g in games:
        if _tr_norm(g["name"]) == q:
            return g
    # 2) İçinde geçen eşleşme
    for g in games:
        if q in _tr_norm(g["name"]):
            return g
    # 3) Kelime bazlı eşleşme
    q_words = set(q.split())
    best: Optional[Tuple[int, Dict[str, str]]] = None
    for g in games:
        g_words = set(_tr_norm(g["name"]).split())
        score = len(q_words & g_words)
        if score > 0 and (best is None or score > best[0]):
            best = (score, g)
    return best[1] if best else None


def launch_game(query: str) -> Tuple[bool, str]:
    """İsmi verilen Steam veya Epic oyununu başlatır."""
    game = find_game(query)
    if not game:
        return False, f"'{query}' ile eşleşen kurulu Steam veya Epic oyunu bulunamadı."
    uri = game["uri"]
    try:
        if os.name == "nt":
            os.startfile(uri)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", uri])
        return True, f"{game['name']} ({game['platform'].upper()}) başlatılıyor..."
    except Exception as exc:
        return False, f"{game['name']} başlatılamadı: {exc}"


if __name__ == "__main__":
    installed = list_installed_games()
    print(f"Bulunan kurulu oyun sayisi: {len(installed)}")
    for g in installed:
        print(f" - [{g['platform'].upper()}] {g['name']} (id={g['id']})")
