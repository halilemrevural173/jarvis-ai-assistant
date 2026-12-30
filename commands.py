# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Çevrimdışı '/' Komutları, Dry-Run Onay, Sıralı Streaming TTS & Thought-Signature Korumalı Araç Döngüsü."""

import os
import io
import re
import ast
import csv
import json
import time
import base64
import shutil
import difflib
import hashlib
import secrets
import platform
import sqlite3
import ctypes
import threading
import subprocess
import webbrowser
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Callable

from google.genai import types

import settings
from settings import (
    HAS_PIL, HAS_PYGAME, HAS_PYAUDIO, APP_VERSION, ASSISTANT_NAME,
    BACKUP_DIR, SCREENSHOTS_DIR, EXPORTS_DIR, QUICK_NOTES_FILE,
    HTTP_PORT, TR_TZ, HOLIDAYS_TR, APP_GROUPS, ENABLE_PC_CONTROL,
    EYE_THEMES, LANG_LOCKS, REPLY_STYLES, CUSTOM_PERSONAS, FORBIDDEN_PHRASES,
    command_stats, custom_aliases, clip_history, clip_lock, undo_stack, undo_lock,
    scratchpad_items, scratchpad_lock, api_key_stats, api_stats_lock,
    telemetry_lock, telemetry_data, get_state, set_state, tr_lower,
    save_settings_atomic, safe_eval_math, parse_reminder_time,
    read_os_clipboard, copy_to_windows_clipboard, generate_qr_matrix,
    check_network_quick, get_local_ip, get_windows_autostart_status,
    set_windows_autostart, get_recent_logs, set_pending_confirmation,
    pop_pending_confirmation, peek_pending_confirmation,
)
from ai_router import ai_router, try_local_intent, run_agent_loop
from audio import (
    speak, enqueue_tts_sentence, clear_tts_queue, play_earcon,
    set_voice_by_name, apply_voice_profile, set_ambient_sound, set_binaural_beats,
)
from body_bridge import robot_bridge, run_saved_macro
from rag import format_rag_results, index_notes_folder
from voice_context import build_voice_context_snapshot, normalize_voice_transcript, format_voice_context_report
from news_module import format_news_report, build_news_speech_text
from plugins_mgr import dispatch_plugin_command, get_plugin_commands, list_plugins_report, load_plugins, call_mcp_tool, get_mcp_tools
from services import (
    safe_kill_process, launch_app_item, activate_background_audio, send_media_key,
    get_spotify_track, set_brightness_win, crop_screen_region, append_quick_note_line,
    backup_quick_notes_file, list_open_windows_win, fetch_pc_system_stats,
    preview_organize_downloads, execute_organize_downloads, check_internet_speed,
    analyze_local_file, summarize_web_url, run_system_diagnostics, activate_night_mode,
    restore_latest_backup, run_sourced_web_search, FileSwissArmyKnife,
    get_neuro_engine, get_auto_engine, run_scene, run_self_test,
)

if HAS_PIL:
    from PIL import ImageGrab

ALL_KNOWN_CMDS: List[str] = sorted({
    "yardim", "kokpit", "sabah", "aksam", "perf", "surum", "son_durum",
    "gorev", "gorevler", "tamamla", "gorev_ertele", "gorev_temizle", "alt_gorev",
    "hatirlat_saat", "hatirlat_gunluk", "hatirlaticilar", "ertele", "iptal",
    "not", "notlar", "not_sil", "not_aktar", "not_yedek", "gecici", "sabitle", "sabitler",
    "bilgi_duzenle", "hafiza_birlestir", "geri_al", "api_durum", "mikrofon_esik", "ses_test",
    "pc_uyku", "gun_ozeti_yaz", "haftalik_rapor", "yansitma", "izleme", "izle_liste",
    "hesap", "birim", "tarih_fark", "gun_ekle", "saat", "dunya_saat", "tatil", "sifre",
    "metin", "sec", "zar", "hash", "b64", "qr", "regex", "renk",
    "aliskanlik", "harca", "butce", "abonelik", "fatura", "sayac_ekle", "sayaclar", "say",
    "snippet", "sablon", "karar", "karar_matrisi", "ruh_hali", "zettel", "fikir_canlandir",
    "yapma", "yapma_ihlal", "sureli_not", "sureli_notlar", "alinti", "ruya", "ruya_liste",
    "graf_bagla", "proje_hedef", "terim", "olay", "olaylar", "bekle48", "kontrol",
    "kural_oto", "celiski", "kelime_analiz", "ritim_analizi", "pomo", "kronometre",
    "deneme", "konular", "zayif_konular", "hatalar", "tekrar", "rag", "plan",
    "ekran_soru", "ekran_kopyala", "kod_analiz", "kod_ozet", "link_ozet", "dosya",
    "dosya_bilgi", "donustur", "pdf_islem", "pdf_birlestir", "pdf_bol", "diff",
    "json_incele", "csv_incele", "indir_duzenle", "hiz_testi", "ag_tara", "ag_durum",
    "spotify_sarki", "acik_pencereler", "ortam", "tani", "self_test", "hata_raporu", "gece_modu",
    "yedek", "sifreli_yedek", "geri_yukle", "hava", "sehir", "gs_mac", "f1", "spor",
    "kaynak", "ambiyans", "binaural", "bip", "ses", "profil", "dil", "sessiz", "mute",
    "persona", "noro", "sahne", "medya", "uyandir", "sohbet_ad", "sohbet_grup",
    "sohbet_sil", "sohbet_birlestir", "disa_aktar", "gizlilik", "db_durum", "ara",
    "istatistik", "komut_sayaci", "odak_ses", "spotify", "grup", "ekran", "kucult",
    "parlaklik", "pano_gecmis", "pano_geri", "pano_temizle", "pano_say", "makro",
    "ileri", "geri", "sol", "sag", "dur", "dolas", "govde_kilit", "govde_durum",
    "telemetri", "spoiler_koruma", "tema", "sistem", "durum", "live", "komuta",
    "panik", "alias", "komut_bul", "yardim_ekstra", "otobaslat", "eklentiler",
    "ajan", "loglar", "onayla", "iptal_onay", "haber", "haber_oku", "ses_baglam", "kapat",
})

chat_lock = threading.Lock()
_last_user_msg_sig = ("", 0.0)
_sleep_timer_obj: Optional[threading.Timer] = None
_sleep_timer_end: float = 0.0
_wake_watcher_ref = None


def attach_wake_watcher(watcher):
    global _wake_watcher_ref
    _wake_watcher_ref = watcher


def get_all_commands_with_plugins() -> List[str]:
    return sorted(set(ALL_KNOWN_CMDS) | set(get_plugin_commands()))


def _apply_text_aliases(user_in: str) -> str:
    words = (user_in or "").split()
    if not words or not custom_aliases:
        return user_in
    return " ".join(custom_aliases.get(tr_lower(w.strip(".,!?;:")), w) for w in words)


def _clean_cliche_reply(reply_txt: str) -> str:
    out = (reply_txt or "").strip()
    low = tr_lower(out)
    for phrase in FORBIDDEN_PHRASES:
        if low.startswith(phrase):
            out = out[len(phrase):].lstrip(" ,.!:-")
            low = tr_lower(out)
    return out or reply_txt


def _convert_units(spec: str) -> str:
    toks = (spec or "").strip().split()
    if len(toks) < 3:
        return "Kullanım: /birim 15 km mil | /birim 72 F C | /birim 4 gb mb | /birim 75 kg lb"
    try:
        val = float(toks[0].replace(",", "."))
    except ValueError:
        return "Geçerli sayı girin."
    u1, u2 = tr_lower(toks[1]), tr_lower(toks[2])
    if u1 == "c" and u2 == "f":
        return f"{val}°C = {val * 9 / 5 + 32:.1f}°F"
    if u1 == "f" and u2 == "c":
        return f"{val}°F = {(val - 32) * 5 / 9:.1f}°C"
    if u1 == "c" and u2 == "k":
        return f"{val}°C = {val + 273.15:.2f} K"
    if u1 == "k" and u2 == "c":
        return f"{val} K = {val - 273.15:.2f}°C"
    groups = [
        {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "inc": 0.0254, "inç": 0.0254, "ft": 0.3048, "yd": 0.9144, "mil": 1609.344},
        {"mg": 0.001, "g": 1.0, "kg": 1000.0, "lb": 453.59237, "oz": 28.349523125},
        {"b": 1.0, "kb": 1024.0, "mb": 1024.0 ** 2, "gb": 1024.0 ** 3, "tb": 1024.0 ** 4},
        {"sn": 1.0, "dk": 60.0, "saat": 3600.0},
    ]
    for grp in groups:
        if u1 in grp and u2 in grp:
            return f"{val:g} {u1} = {val * grp[u1] / grp[u2]:.6g} {u2}"
    return f"Dönüşüm desteklenmiyor: {u1} -> {u2}"


def _date_calc(spec: str) -> str:
    toks = (spec or "").strip().split()
    if not toks:
        return "Kullanım: /tarih_fark 2027-06-19 veya /gun_ekle 45"
    today = datetime.now(TR_TZ).date()
    if toks[0].lstrip("+-").isdigit() and len(toks) == 1:
        res_d = today + timedelta(days=int(toks[0]))
        return f"{today} + {int(toks[0])} gün = {res_d} ({res_d.strftime('%A')})"
    try:
        tgt = datetime.strptime(toks[0], "%Y-%m-%d").date()
    except ValueError:
        return "Tarih YYYY-AA-GG olmalı."
    diff = (tgt - today).days
    wkdays = sum(1 for i in range(1, abs(diff) + 1) if (today + timedelta(days=i if diff >= 0 else -i)).weekday() < 5)
    return f"{tgt} ile {today} arası: {diff} gün (~{diff / 7:.1f} hafta, {wkdays} iş günü)."


def _world_time(city: str = "") -> str:
    cities = {"istanbul": 3, "ankara": 3, "izmir": 3, "tarsus": 3, "londra": 0, "london": 0, "berlin": 1, "paris": 1, "roma": 1, "newyork": -5, "nyc": -5, "losangeles": -8, "tokyo": 9, "dubai": 4, "moskova": 3}
    now_u = datetime.now(timezone.utc)
    q = tr_lower((city or "").strip()).replace(" ", "")
    if not q or q in ("hepsi", "all", "tumu", "tümü"):
        sample = [("İST", 3), ("LON", 0), ("BER", 1), ("NYC", -5), ("TOK", 9), ("DXB", 4)]
        return "Dünya Saatleri: " + " | ".join(f"{lbl}: {(now_u + timedelta(hours=off)).strftime('%H:%M')}" for lbl, off in sample)
    if q in cities:
        return f"{q.upper()} (UTC{cities[q]:+d}): {(now_u + timedelta(hours=cities[q])).strftime('%d.%m.%Y %H:%M')}"
    return "Şehir bulunamadı (istanbul, londra, berlin, newyork, tokyo, dubai, hepsi)."


def _text_tool(op: str, txt: str) -> str:
    o = tr_lower((op or "").strip())
    s = txt or ""
    if o in ("buyuk", "büyük", "upper"):
        return s.upper()
    if o in ("kucuk", "küçük", "lower"):
        return tr_lower(s)
    if o in ("baslik", "başlık", "title"):
        return s.title()
    if o in ("ters", "reverse"):
        return s[::-1]
    if o in ("say", "satir_say", "kelime_say"):
        return f"Satır: {len(s.splitlines())} | Kelime: {len(s.split())} | Karakter: {len(s)}"
    if o in ("benzersiz", "tekillestir"):
        seen = []
        for ln in s.splitlines():
            if ln not in seen:
                seen.append(ln)
        return "\n".join(seen)
    if o == "slug":
        return re.sub(r"[^a-z0-9]+", "-", tr_lower(s.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")))).strip("-")
    return "Kullanım: /metin <buyuk|kucuk|baslik|ters|say|benzersiz|slug> <metin>"


def handle_offline_command(raw_text: str, memory, suite, live_mgr, tools: Optional[List[Any]] = None) -> Optional[str]:
    global _sleep_timer_obj, _sleep_timer_end
    txt = (raw_text or "").strip()
    if not txt.startswith("/"):
        return None
    parts = txt[1:].split(maxsplit=1)
    cmd = tr_lower(parts[0])
    arg = parts[1].strip() if len(parts) > 1 else ""
    command_stats[cmd] = command_stats.get(cmd, 0) + 1

    plug_res = dispatch_plugin_command(cmd, arg)
    if plug_res is not None:
        return plug_res

    if cmd == "onayla":
        item = pop_pending_confirmation()
        if not item:
            return "Onay bekleyen işlem yok (veya süresi doldu)."
        try:
            return str(item["cb"]())
        except Exception as e:
            return f"Onaylı işlem hatası: {e}"
    if cmd == "iptal_onay":
        item = pop_pending_confirmation()
        return f"İşlem iptal edildi: {item['label']}" if item else "İptal edilecek bekleyen işlem yok."

    if cmd in ("yardim", "help"):
        return (
            f"Robot Core {APP_VERSION} Öne Çıkan Komutlar:\n"
            "- Günlük: /kokpit, /sabah, /aksam, /haftalik_rapor, /yansitma <bugün>|<yarın>, /gorev, /gorevler, /tamamla, /hatirlat_saat, /not\n"
            "- v35+: /ajan <görev>, /sahne [calisma|mac|film|uyku], /tekrar [ekle|kuyruk|puan], /rag <sorgu>, /zayif_konular, /fatura [ekle|tamam], /eklentiler [yenile], /self_test, /hata_raporu, /hafiza_birlestir, /sifreli_yedek [parola], /loglar, /medya [play_pause|next|prev|vol_up|vol_down|mute], /uyandir [ac|kapat]\n"
            "- Tüm liste: /yardim_ekstra | Arama: /komut_bul <kelime>"
        )

    if cmd == "sahne":
        return run_scene(arg, suite) if arg else "Sahneler: calisma, mac, film, uyku (/sahne calisma)"
    if cmd == "medya":
        return send_media_key(arg or "play_pause")
    if cmd in ("oynat", "duraklat"):
        return send_media_key("play_pause")
    if cmd == "sonraki":
        return send_media_key("next")
    if cmd == "onceki":
        return send_media_key("prev")
    if cmd == "uyandir":
        if not _wake_watcher_ref:
            return "Wake-word modülü hazır değil."
        return _wake_watcher_ref.stop() if tr_lower(arg) in ("kapat", "dur", "off") else _wake_watcher_ref.start()
    if cmd == "eklentiler":
        if tr_lower(arg) in ("yenile", "reload"):
            return f"{load_plugins()} eklenti yeniden yüklendi.\n{list_plugins_report()}"
        return list_plugins_report()

    if cmd == "ajan":
        if not arg:
            mcp_cnt = len(get_mcp_tools())
            return (
                f"Kullanım: /ajan <görev>\n"
                f"Örnek: /ajan Sistem bilgisini ve ders_notlari listesini kontrol edip özetle.\n"
                f"Aktif MCP aracı: {mcp_cnt}"
            )

        def mcp_list() -> str:
            """Aktif MCP sunucularını ve kullanılabilir araçların listesini döndürür."""
            mtools = get_mcp_tools()
            if not mtools:
                return "Aktif MCP aracı yok."
            return "\n".join(
                f"- {t['server']}.{t['name']}: {t['description'] or 'Açıklama yok'}"
                for t in mtools
            )

        def mcp_call(sunucu: str, arac: str, args_json: str = "{}") -> str:
            """Belirtilen MCP sunucusundaki aracı JSON argümanlarıyla çalıştırır."""
            try:
                parsed = json.loads(args_json or "{}")
                if not isinstance(parsed, dict):
                    return "Hata: args_json bir JSON nesnesi olmalı."
            except Exception as exc:
                return f"Geçersiz JSON argüman: {exc}"
            return call_mcp_tool(sunucu, arac, parsed)

        agent_tools: List[Any] = [mcp_list, mcp_call]
        seen_names = {fn.__name__ for fn in agent_tools}
        for fn in (tools or []):
            fn_name = getattr(fn, "__name__", None)
            if callable(fn) and fn_name and fn_name not in seen_names:
                agent_tools.append(fn)
                seen_names.add(fn_name)

        sys_inst = _build_system_instruction(memory) + (
            "\nAJAN MODU: Gerekirse önce mcp_list ile araçları gör, ardından mcp_call ile "
            "sırayla araçları çağır ve sonunda kullanıcıya kısa, net bir Türkçe özet ver."
        )
        res = run_agent_loop(arg, tools=agent_tools, system_instruction=sys_inst, max_steps=6)
        steps = res.get("steps") or []
        out_txt = (res.get("text") or "").strip()
        if steps:
            trail = " -> ".join(f"{s['tool']}({'ok' if s['ok'] else 'hata'})" for s in steps)
            out_txt += f"\n\n[Adımlar ({len(steps)}): {trail}]"
        return out_txt

    if cmd == "self_test":
        return run_self_test(memory)
    if cmd == "hata_raporu":
        import sys
        diag_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "self_diag.py")
        if not os.path.exists(diag_path):
            return "self_diag.py bulunamadı."
        try:
            proc = subprocess.run(
                [sys.executable, diag_path],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            out = (proc.stdout or proc.stderr or "").strip()
            return out[-3500:] if out else f"self_diag.py tamamlandı (çıkış kodu: {proc.returncode})."
        except Exception as exc:
            return f"Hata raporu çalıştırılamadı: {exc}"
    if cmd == "loglar":
        n = int(arg) if arg.isdigit() else 25
        logs = get_recent_logs(n)
        return "\n".join(logs) if logs else "Henüz log kaydı yok."
    if cmd == "hafiza_birlestir":
        return memory.consolidate_facts_report()
    if cmd == "haftalik_rapor":
        return memory.generate_weekly_report()
    if cmd == "yansitma":
        if not arg or "|" not in arg:
            return "Kullanım: /yansitma <bugünün öne çıkanı> | <yarının ilk işi>"
        p = arg.split("|", 1)
        return memory.save_reflection(p[0], p[1])
    if cmd == "zayif_konular":
        return memory.get_weak_topics_report()
    if cmd == "rag":
        if tr_lower(arg) in ("indeksle", "yenile"):
            return f"{index_notes_folder(memory)} dosya indekslendi (ders_notlari/)."
        return format_rag_results(memory, arg) if arg else "Kullanım: /rag <aranacak konu> veya /rag indeksle"
    if cmd == "tekrar":
        toks = arg.split(maxsplit=1)
        sub = tr_lower(toks[0]) if toks else "kuyruk"
        rest = toks[1].strip() if len(toks) > 1 else ""
        if sub == "ekle":
            p = [x.strip() for x in rest.split("|")]
            if len(p) < 2:
                return "Kullanım: /tekrar ekle <soru> | <cevap> [| konu]"
            return memory.add_srs_card(p[0], p[1], p[2] if len(p) > 2 else "Genel")
        if sub == "puan":
            pt = rest.split()
            if len(pt) >= 2 and pt[0].lstrip("#").isdigit() and pt[1].isdigit():
                return memory.review_srs_card(int(pt[0].lstrip("#")), int(pt[1]))
            return "Kullanım: /tekrar puan <kart_id> <0-5>"
        cards = memory.due_srs_cards(10)
        if not cards:
            return "Bugün vadesi gelen SM-2 tekrar kartı yok! (/tekrar ekle soru | cevap)"
        return "Bugün Tekrar Edilecekler:\n" + "\n".join(
            f"#{c['id']} [{c['topic']}] S: {c['front']} | C: {c['back']} (aralık: {c['interval_days']}g)" for c in cards
        )
    if cmd == "fatura":
        toks = arg.split()
        if not toks or tr_lower(toks[0]) in ("liste", "list"):
            return memory.bill_op("list")
        sub = tr_lower(toks[0])
        if sub in ("tamam", "odendi", "ödendi") and len(toks) >= 2:
            return memory.bill_op("done", name=toks[1])
        if sub == "ekle" and len(toks) >= 3:
            amt = float(toks[3].replace(",", ".")) if len(toks) >= 4 and toks[3].replace(",", ".").replace(".", "", 1).isdigit() else 0.0
            kd = toks[4] if len(toks) >= 5 else "fatura"
            return memory.bill_op("ekle", name=toks[1], due_date=toks[2], kind=kd, amount=amt)
        return "Kullanım: /fatura | /fatura ekle <ad> <YYYY-AA-GG> [tutar] [tur] | /fatura tamam <#id>"
    if cmd == "sifreli_yedek":
        return memory.export_encrypted_backup_zip(password=arg.strip())

    if cmd == "kokpit":
        now_s = datetime.now(TR_TZ).strftime("%d.%m.%Y %H:%M")
        tasks = memory.get_tasks()
        rems = memory.get_pending_reminders()
        due_srs = len(memory.due_srs_cards(50))
        bills = len(memory.get_upcoming_bills(3))
        wx = get_state("last_weather_summary") or "Henüz çekilmedi (/hava)"
        return (
            f"Günlük Kokpit ({now_s})\n"
            f"- Açık Görev: {len(tasks)} | Hatırlatıcı: {len(rems)} | Tekrar Kartı: {due_srs} | Yaklaşan Fatura: {bills}\n"
            f"- Pomodoro: {suite.pomo_status()} | DND: {'AÇIK' if settings.dnd_active else 'Kapalı'}\n"
            f"- Hava: {wx}\n- {memory.budget_summary(30)}\n"
            f"- Aktif Model: {get_state('active_model')} | Mod: {get_state('comm_mode')} | Sessiz: {get_state('silent_mode')}"
        )
    if cmd == "sabah":
        tasks = memory.get_tasks()
        top3 = ", ".join(t["title"] for t in tasks[:3]) if tasks else "Açık görev yok"
        wx = get_state("last_weather_summary") or suite.get_weather()
        sp_part = "" if settings.spoiler_protection else f" | {suite.get_gs_matchday_summary()}"
        bills = memory.get_upcoming_bills(3)
        b_part = f" | Yaklaşan fatura/bakım: {len(bills)}" if bills else ""
        return f"Sabah Özeti ({datetime.now(TR_TZ).strftime('%d.%m.%Y %H:%M')}): {wx} | İlk 3 Görev: {top3}{sp_part}{b_part}"
    if cmd == "aksam":
        ts_all = memory.get_tasks(include_done_today=True)
        return f"Akşam Özeti: Bugün {sum(1 for t in ts_all if t['done'])} görev tamamlandı, {sum(1 for t in ts_all if not t['done'])} açık görev kaldı. {memory.get_study_summary(1)}"
    if cmd == "perf":
        up_min = int((time.time() - settings.start_ts) // 60)
        try:
            from observability import get_metrics_summary
            obs_line = "\n" + get_metrics_summary()
        except Exception as _obs_err:
            obs_line = f"\nMetrik yüklenemedi: {_obs_err}"
        return (
            f"Çalışma Süresi: {up_min} dk | Aktif Thread: {threading.active_count()} | "
            f"Mesaj: {settings.msg_count} | Araç: {settings.tool_count} | "
            f"Gecikme: {get_state('last_latency_sec')}s | Model: {get_state('active_model')}"
            + obs_line
        )
    if cmd == "surum":
        return f"Robot Core {APP_VERSION} (Modüler) | Python {platform.python_version()} | SQLite {sqlite3.sqlite_version} (FTS5:{memory.has_fts5}) | Pygame:{HAS_PYGAME} | PyAudio:{HAS_PYAUDIO} | PIL:{HAS_PIL}"

    if cmd == "hesap":
        return safe_eval_math(arg)
    if cmd == "birim":
        return _convert_units(arg)
    if cmd in ("tarih_fark", "gun_ekle"):
        return _date_calc(arg or "7")
    if cmd in ("saat", "dunya_saat"):
        return _world_time(arg)
    if cmd == "tatil":
        today_s = datetime.now(TR_TZ).strftime("%Y-%m-%d")
        for d_str, name in HOLIDAYS_TR:
            if d_str >= today_s:
                return f"Sıradaki resmi tatil: {name} ({d_str}) - {(datetime.strptime(d_str, '%Y-%m-%d').date() - datetime.now(TR_TZ).date()).days} gün sonra."
        return "2027 tatil takvimi tamamlandı."
    if cmd == "sifre":
        n = max(8, min(64, int(arg))) if arg.isdigit() else 16
        pwd = "".join(secrets.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*") for _ in range(n))
        return f"Yeni parola ({n} karakter) üretildi ve panoya kopyalandı." if copy_to_windows_clipboard(pwd) else f"Pano kullanılamadı. Yeni parola: {pwd}"
    if cmd == "metin":
        toks = arg.split(maxsplit=1)
        return _text_tool(toks[0], toks[1]) if len(toks) == 2 else _text_tool("", "")
    if cmd == "sec":
        opts = [x.strip() for x in re.split(r"[,;]+", arg) if x.strip()]
        return f"Seçim: {secrets.choice(opts)}" if opts else "Kullanım: /sec kahve, çay, su"
    if cmd == "zar":
        sides = int(arg) if arg.isdigit() and int(arg) > 1 else 6
        return f"Zar (1..{sides}): {secrets.randbelow(sides) + 1}"
    if cmd == "hash":
        toks = arg.split(maxsplit=1)
        if len(toks) < 2:
            return "Kullanım: /hash <sha256|sha1|md5> <metin>"
        a, raw = tr_lower(toks[0]), toks[1].encode("utf-8")
        return hashlib.md5(raw).hexdigest() if a == "md5" else (hashlib.sha1(raw).hexdigest() if a == "sha1" else hashlib.sha256(raw).hexdigest())
    if cmd == "b64":
        toks = arg.split(maxsplit=1)
        if len(toks) < 2:
            return "Kullanım: /b64 <encode|decode> <metin>"
        try:
            return base64.b64decode(toks[1].encode("ascii")).decode("utf-8", errors="replace") if tr_lower(toks[0]) in ("decode", "coz", "çöz") else base64.b64encode(toks[1].encode("utf-8")).decode("ascii")
        except Exception as e:
            return f"Base64 hatası: {e}"
    if cmd == "qr":
        target = arg or read_os_clipboard()
        if not target:
            return "QR için metin veya pano içeriği gerekli."
        mat = generate_qr_matrix(target)
        out_p = os.path.join(EXPORTS_DIR, f"qr_{int(time.time())}.txt")
        with open(out_p, "w", encoding="utf-8") as f:
            f.write("\n".join("".join("██" if cell else "  " for cell in row) for row in mat) + "\n")
        return f"QR kod üretildi ({len(mat)}x{len(mat)}): {out_p}"

    if cmd == "gorev" and arg:
        memory.add_task(arg)
        return f"Görev eklendi: {arg}"
    if cmd == "gorevler":
        ts = memory.get_tasks()
        return " | ".join(f"#{t['id']} {t['title']}" for t in ts) if ts else "Açık görev yok."
    if cmd == "tamamla":
        return memory.complete_task(arg)
    if cmd == "gorev_temizle":
        return f"{memory.clear_done_tasks()} tamamlanan görev temizlendi."
    if cmd == "hatirlat_saat":
        toks = arg.split()
        if len(toks) >= 3 and tr_lower(toks[0]) in ("yarın", "yarin"):
            t_spec, msg = f"{toks[0]} {toks[1]}", " ".join(toks[2:])
        elif len(toks) >= 2:
            t_spec, msg = toks[0], " ".join(toks[1:])
        else:
            return "Kullanım: /hatirlat_saat 21:30 Su iç"
        ts_target = parse_reminder_time(t_spec)
        if ts_target is None:
            return "Geçersiz saat formatı (ör. 21:30 veya yarin 09:00)."
        rid = memory.add_reminder(msg, ts_target, "none")
        return f"#{rid} hatırlatıcı {datetime.fromtimestamp(ts_target, TR_TZ).strftime('%d.%m %H:%M')} için kuruldu."
    if cmd == "hatirlat_gunluk":
        toks = arg.split(maxsplit=1)
        mins = int(toks[0]) if toks and toks[0].isdigit() else 1440
        msg = toks[1] if len(toks) > 1 else "Günlük rutin hatırlatması"
        return f"#{memory.add_reminder(msg, time.time() + mins * 60, 'daily')} günlük hatırlatıcı {mins} dk sonrası için kuruldu."
    if cmd == "hatirlaticilar":
        rems = memory.get_pending_reminders()
        return "\n".join(f"#{r['id']} [{datetime.fromtimestamp(r['trigger_at'], TR_TZ).strftime('%d.%m %H:%M')}] {r['message']}" for r in rems) if rems else "Bekleyen hatırlatıcı yok."
    if cmd == "ertele":
        toks = arg.split()
        if not toks or not toks[0].lstrip("#").isdigit():
            return "Kullanım: /ertele [id] [dakika]"
        rid = int(toks[0].lstrip("#"))
        mins = int(toks[1]) if len(toks) > 1 and toks[1].isdigit() else 10
        return f"#{rid} hatırlatıcı {mins} dk ertelendi." if memory.trigger_or_snooze_reminder(rid, snooze_min=mins) else "Hatırlatıcı bulunamadı."
    if cmd == "iptal":
        rid_str = arg.lstrip("#").strip()
        return (f"#{rid_str} hatırlatıcı iptal edildi." if memory.cancel_reminder(int(rid_str)) else "Hatırlatıcı bulunamadı.") if rid_str.isdigit() else "Kullanım: /iptal [id]"
    if cmd == "not":
        return append_quick_note_line(arg)
    if cmd == "notlar":
        if not os.path.exists(QUICK_NOTES_FILE):
            return "Not yok."
        with open(QUICK_NOTES_FILE, encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip() and (not arg or tr_lower(arg) in tr_lower(ln))]
        return "\n".join(lines[-25:]) if lines else "Eşleşen not yok."
    if cmd == "not_aktar":
        return append_quick_note_line(arg or get_state("last_reply") or "")
    if cmd == "not_yedek":
        return backup_quick_notes_file()
    if cmd == "izleme":
        if not arg or tr_lower(arg) in ("liste", "listele"):
            return memory.get_watch_spots("")
        toks = arg.split()
        return memory.set_watch_spot(toks[0], " ".join(toks[1:])) if len(toks) >= 2 else memory.get_watch_spots(arg)

    if cmd == "aliskanlik":
        return memory.check_in_habit(arg)
    if cmd == "harca":
        toks = arg.split(maxsplit=2)
        if len(toks) < 2:
            return "Kullanım: /harca <tutar> <kategori> [not]"
        try:
            amt = float(toks[0].replace(",", "."))
        except ValueError:
            return "Geçerli tutar girin."
        return memory.add_expense(amt, toks[1], toks[2] if len(toks) > 2 else "")
    if cmd == "butce":
        return memory.budget_summary(int(arg) if arg.isdigit() else 30)
    if cmd == "sayac_ekle":
        toks = arg.rsplit(maxsplit=1)
        return memory.add_countdown(toks[0], toks[1]) if len(toks) >= 2 else "Kullanım: /sayac_ekle <Ad> <YYYY-AA-GG>"
    if cmd == "sayaclar":
        return memory.list_countdowns()
    if cmd == "karar":
        return memory.list_decisions() if not arg else memory.log_decision(*((arg.split("|", 1) + [""])[:2]))
    if cmd == "ruh_hali":
        toks = arg.split(maxsplit=1)
        return memory.get_mood_heatmap() if (not toks or not toks[0].isdigit()) else memory.log_mood(int(toks[0]), toks[1] if len(toks) > 1 else "")
    if cmd == "zettel":
        if not arg:
            return memory.revive_zettel()
        p = arg.split("|", 2)
        return memory.add_zettel(p[0], p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else "")
    if cmd == "fikir_canlandir":
        return memory.revive_zettel()
    if cmd == "yapma":
        return memory.manage_anti_todo("add" if arg else "list", arg)
    if cmd == "yapma_ihlal":
        return memory.manage_anti_todo("fail", arg)
    if cmd == "sureli_not":
        if not arg:
            return memory.list_expiring_notes()
        toks = arg.rsplit(maxsplit=1)
        days = int(toks[1]) if len(toks) == 2 and toks[1].isdigit() else 7
        return memory.add_expiring_note(toks[0] if len(toks) == 2 and toks[1].isdigit() else arg, days)
    if cmd == "sureli_notlar":
        return memory.list_expiring_notes()
    if cmd in ("alinti", "alinti_ekle"):
        if not arg:
            return memory.manage_quotes("random")
        p = arg.split("|", 1)
        return memory.manage_quotes("add", p[0], p[1] if len(p) > 1 else "Kişisel")
    if cmd in ("ruya", "ruya_liste"):
        if not arg or cmd == "ruya_liste":
            return memory.list_dreams()
        p = arg.split("|", 1)
        return memory.log_dream(p[0], p[1] if len(p) > 1 else "")
    if cmd in ("graf_bagla", "kisi_bagla", "kisi_ag"):
        p = arg.split("|")
        return memory.link_kg(p[0], p[1], p[2]) if len(p) >= 3 else memory.query_kg(arg)
    if cmd in ("proje_hedef", "kilometre_tasi"):
        if not arg:
            return memory.list_milestones()
        p = arg.split("|", 1)
        if tr_lower(p[0].strip()) in ("tamam", "done") and len(p) == 2 and p[1].strip().lstrip("#").isdigit():
            return memory.complete_milestone(int(p[1].strip().lstrip("#")))
        return memory.add_milestone(p[0], p[1] if len(p) > 1 else "Genel Adım")
    if cmd in ("terim", "sozluk_terim"):
        p = arg.split("=", 1)
        return memory.glossary_op(p[0], p[1]) if len(p) == 2 else memory.glossary_op(arg)
    if cmd in ("olay", "olaylar"):
        if not arg or cmd == "olaylar":
            return memory.list_episodes()
        p = arg.split("|", 2)
        return memory.log_episode(p[0], p[1] if len(p) > 1 else p[0], p[2] if len(p) > 2 else "genel")
    if cmd == "bekle48":
        return memory.wait48_op("add" if arg else "list", arg)
    if cmd == "kontrol":
        toks = arg.split(maxsplit=1)
        return memory.checklist_op(toks[0], toks[1] if len(toks) > 1 else "") if toks else memory.checklist_op("list")
    if cmd == "kural_oto":
        ae = get_auto_engine(memory)
        toks = arg.split(maxsplit=1)
        if not toks:
            return ae.list_rules()
        sub, rest = tr_lower(toks[0]), (toks[1].strip() if len(toks) > 1 else "")
        if sub in ("calistir", "çalıştır", "run"):
            return ae.run_rule_now(rest)
        if sub in ("ac", "aç", "enable"):
            return ae.toggle_rule(rest, True)
        if sub in ("kapat", "disable"):
            return ae.toggle_rule(rest, False)
        if sub in ("ekle", "add"):
            p = rest.split(maxsplit=4)
            return ae.add_rule(p[0], tr_lower(p[1]), p[2], [{"type": tr_lower(p[3]), "value": p[4]}]) if len(p) >= 5 else "Kullanım: /kural_oto ekle <ad> <trigger> <deger> <aksiyon_tipi> <deger>"
        return ae.list_rules()
    if cmd == "otobaslat":
        a_low = tr_lower(arg)
        if a_low in ("ac", "aç", "on", "1", "true"):
            return set_windows_autostart(True)
        if a_low in ("kapat", "off", "0", "false"):
            return set_windows_autostart(False)
        return "Windows otomatik başlatma: " + ("AÇIK" if get_windows_autostart_status() else "KAPALI")
    if cmd in ("haber", "haberler"):
        toks = arg.split()
        cat = toks[0] if toks else "gundem"
        lim = int(toks[1]) if len(toks) > 1 and toks[1].isdigit() else 5
        return format_news_report(cat, limit=lim)
    if cmd == "haber_oku":
        cat = arg.strip() or "gundem"
        txt_n = build_news_speech_text(cat, limit=4)
        threading.Thread(target=speak, args=(txt_n, True), daemon=True, name="news-speak").start()
        return txt_n
    if cmd == "ses_baglam":
        ctx_v = build_voice_context_snapshot(
            active_window=str(get_state("active_window_name") or ""),
            flashcard_mode=bool(get_state("flashcard_mode")),
            pomo_active=bool(getattr(suite, "pomo_timer", None)),
            gs_matchday=bool(get_state("gs_matchday")),
            last_reply=str(get_state("last_reply") or ""),
            active_tasks=[t["title"] for t in memory.get_tasks()[:5]],
        )
        return format_voice_context_report(ctx_v)
    if cmd == "kapat":
        set_state("running", False)
        return "Sistem kapatılıyor..."

    if cmd == "indir_duzenle":
        plan, preview = preview_organize_downloads()
        if not plan:
            return preview
        if tr_lower(arg) in ("hemen", "force", "onayla"):
            return execute_organize_downloads(plan)
        set_pending_confirmation("İndirilenleri düzenle", lambda p=plan: execute_organize_downloads(p))
        return preview + "\n\nUygulamak için /onayla, vazgeçmek için /iptal_onay yaz."

    if cmd == "pomo":
        a_low = tr_lower(arg)
        return suite.stop_pomodoro() if a_low in ("dur", "durdur", "stop") else (suite.pomo_status() if a_low == "durum" else suite.start_pomodoro(int(arg) if arg.isdigit() else 25))
    if cmd == "kronometre":
        return suite.stopwatch_action(arg or "durum")
    if cmd == "deneme":
        return suite.exam_clock_status() if tr_lower(arg) == "durum" else suite.start_exam_clock(arg or "TYT")
    if cmd == "konular":
        return memory.topic_progress_summary()
    if cmd == "hatalar":
        return memory.list_mistakes(arg)
    if cmd == "plan":
        tasks = memory.get_tasks()
        t_str = ", ".join(t["title"] for t in tasks[:6]) if tasks else "Genel tekrar"
        return ai_router.generate(f"Açık görevler: {t_str}. Odak: {arg or 'dengeli gün'}. Saatlik 4-5 maddelik kısa plan oluştur.", fast=True)
    if cmd == "ekran_soru":
        if not HAS_PIL:
            return "Ekran sorusu özelliği için Pillow kurulu değil (pip install pillow)."
        img = crop_screen_region(ImageGrab.grab(), arg or "orta")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        res = ai_router.generate_raw([types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png"), "Seçili ekrandaki soruyu düz Türkçe ile açıkla."], timeout=22)
        return getattr(res, "text", None) or "Çözüm üretilemedi."
    if cmd == "kod_analiz":
        src = arg or read_os_clipboard()
        return ai_router.generate(f"Şu kod/hata çıktısındaki sorunu açıkla ve düzelt:\n{src[:4500]}", timeout=18) if src else "Analiz edilecek kod veya pano boş."
    if cmd == "link_ozet":
        return summarize_web_url(arg)
    if cmd == "dosya":
        return analyze_local_file(arg)
    if cmd == "donustur":
        toks = arg.rsplit(maxsplit=1)
        return FileSwissArmyKnife.convert_file(toks[0], toks[1]) if len(toks) == 2 else "Kullanım: /donustur <dosya_yolu> <uzanti>"
    if cmd in ("pdf_islem", "pdf_birlestir", "pdf_bol"):
        if cmd == "pdf_birlestir":
            return FileSwissArmyKnife.pdf_tool("merge", arg)
        if cmd == "pdf_bol":
            toks = arg.rsplit(maxsplit=1)
            return FileSwissArmyKnife.pdf_tool("split", toks[0], toks[1]) if (len(toks) == 2 and re.match(r"^\d+\s*-\s*\d+$", toks[1].strip())) else FileSwissArmyKnife.pdf_tool("split", arg, "")
        toks = arg.split(maxsplit=2)
        return FileSwissArmyKnife.pdf_tool(toks[0], toks[1], toks[2] if len(toks) > 2 else "") if len(toks) >= 2 else "Kullanım: /pdf_islem <merge|split> <dosyalar> [1-3]"
    if cmd in ("diff", "metin_fark"):
        p = arg.split("|||", 1)
        return FileSwissArmyKnife.diff_texts(p[0], p[1]) if len(p) == 2 else "Kullanım: /diff <metin1> ||| <metin2>"
    if cmd == "hiz_testi":
        return check_internet_speed()
    if cmd == "tani":
        return run_system_diagnostics()
    if cmd == "gece_modu":
        return activate_night_mode()
    if cmd == "geri_yukle":
        return restore_latest_backup(arg or "db", memory=memory)
    if cmd == "hava":
        return suite.get_weather(arg)
    if cmd == "sehir" and arg:
        set_state("default_city", arg)
        save_settings_atomic()
        return f"Varsayılan şehir: {arg}"
    if cmd == "gs_mac":
        return suite.get_gs_matchday_summary()
    if cmd == "f1":
        return suite.get_f1_next()
    if cmd == "spor":
        return f"{suite.get_gs_matchday_summary()} | {suite.get_f1_next()}"
    if cmd == "kaynak" and arg:
        return run_sourced_web_search(arg)
    if cmd == "ambiyans":
        return set_ambient_sound(arg or "kapali")
    if cmd == "binaural":
        return set_binaural_beats(arg or "kapat")
    if cmd == "bip":
        play_earcon(tr_lower(arg or "ok"))
        return "Sesli geri bildirim (earcon) çalındı."
    if cmd == "ses" and arg:
        return set_voice_by_name(arg)
    if cmd == "profil" and arg:
        return apply_voice_profile(arg)
    if cmd == "dil":
        v = tr_lower(arg)
        if v in LANG_LOCKS:
            set_state("lang_lock", v)
            save_settings_atomic()
            return f"Dil kilidi '{v}' yapıldı."
        return "Kullanım: /dil [oto|tr|en]"
    if cmd == "sessiz":
        sm = (not get_state("silent_mode")) if not arg else tr_lower(arg) in ("ac", "aç", "on", "1", "true")
        set_state("silent_mode", sm)
        set_state("voice_enabled", get_state("comm_mode") == "text_voice" and not sm)
        save_settings_atomic()
        return "Sessiz mod açıldı (kaydedildi)." if sm else "Sessiz mod kapatıldı (kaydedildi)."
    if cmd == "mute":
        lm = (not get_state("live_muted")) if not arg else tr_lower(arg) in ("ac", "aç", "on", "1", "true")
        set_state("live_muted", lm)
        return "Live mikrofon kapalı." if lm else "Live mikrofon açık."
    if cmd == "persona":
        p_key = tr_lower(arg)
        with telemetry_lock:
            if not p_key:
                return f"Aktif Persona: {telemetry_data.get('persona_override') or 'varsayilan'} | Seçenekler: {', '.join(CUSTOM_PERSONAS.keys())}, sifirla"
            if p_key in ("sifirla", "sıfırla", "kapat", "normal", "default"):
                telemetry_data["persona_override"] = ""
                return "Persona sıfırlandı."
            if p_key not in CUSTOM_PERSONAS:
                CUSTOM_PERSONAS[p_key] = arg
            telemetry_data["persona_override"] = p_key
        return f"Persona '{p_key}' aktif edildi."
    if cmd in ("noro", "nöro", "endokrin"):
        ne = get_neuro_engine(memory)
        a_low = tr_lower(arg)
        return ne.set_enabled(True) if a_low in ("ac", "aç", "on", "true", "1") else (ne.set_enabled(False) if a_low in ("kapat", "off", "false", "0") else (ne.set_enabled(not ne.is_enabled()) if a_low in ("toggle", "degistir", "değiştir") else ne.status_report()))
    if cmd == "sohbet_ad" and arg:
        return "Sohbet adı güncellendi." if memory.rename_session(memory.current_session_id, arg) else "Güncellenemedi."
    if cmd == "sohbet_grup" and arg:
        return f"Sohbet grubu '{arg}' yapıldı." if memory.set_session_group(memory.current_session_id, arg) else "Güncellenemedi."
    if cmd == "sohbet_sil":
        return "Aktif sohbet silindi." if memory.delete_session(memory.current_session_id) else "Son kalan sohbet silinemez."
    if cmd == "disa_aktar":
        return f"Dışa aktarıldı: {memory.export_current_session()}"
    if cmd == "gizlilik":
        pm = (not get_state("privacy_mode")) if not arg else tr_lower(arg) in ("ac", "aç", "on", "1")
        set_state("privacy_mode", pm)
        return "Gizlilik modu açık." if pm else "Gizlilik modu kapalı."
    if cmd == "db_durum":
        return memory.db_stats_summary()
    if cmd == "ara":
        hits = memory.search_messages(arg)
        return "\n".join(f"[{h['title']}] {h['role']}: {h['text'][:120]}" for h in hits) if hits else "Eşleşme yok."
    if cmd == "odak_ses":
        return activate_background_audio(arg)
    if cmd == "spotify" and ENABLE_PC_CONTROL and os.name == "nt":
        os.startfile("spotify:")
        return "Spotify açıldı."
    if cmd == "grup" and arg and ENABLE_PC_CONTROL and os.name == "nt":
        items = APP_GROUPS.get(tr_lower(arg).replace(" ", "_")) or []
        if not items:
            return f"Grup bulunamadı ({', '.join(APP_GROUPS.keys())})."
        for it in items:
            try:
                launch_app_item(it)
            except Exception:
                pass
        return f"{arg} grubu açıldı: {', '.join(items)}."
    if cmd == "ekran":
        if not HAS_PIL:
            return "Ekran görüntüsü için Pillow kurulu değil (pip install pillow)."
        fp = os.path.join(SCREENSHOTS_DIR, f"ekran_{datetime.now(TR_TZ).strftime('%Y%m%d_%H%M%S')}.png")
        ImageGrab.grab().save(fp, format="PNG")
        return f"Ekran kaydedildi: {fp}"
    if cmd == "kucult" and os.name == "nt":
        ctypes.windll.shell32.ShellExecuteW(None, "open", "powershell", '-NoProfile -Command "(New-Object -ComObject Shell.Application).MinimizeAll()"', None, 0)
        return "Pencereler küçültüldü."
    if cmd == "parlaklik" and arg.isdigit():
        return set_brightness_win(int(arg))
    if cmd == "makro":
        macros = get_state("saved_macros") or {}
        return ("Makrolar: " + (", ".join(macros.keys()) if macros else "Yok.")) if (not arg or tr_lower(arg) in ("liste", "listele")) else run_saved_macro(arg)
    if cmd in ("ileri", "gel", "geri", "git", "sol", "sag", "sağ", "dur", "dolas"):
        return robot_bridge.move(cmd, duration_sec=float(arg) if arg.replace(".", "", 1).isdigit() else 2.5)
    if cmd == "govde_kilit":
        settings.body_lock_active = tr_lower(arg) in ("ac", "aç", "on", "1", "true", "")
        return "Gövde hareket kilidi AKTİF (hareket engellendi)." if settings.body_lock_active else "Gövde hareket kilidi KAPALI (hareket serbest)."
    if cmd == "spoiler_koruma":
        settings.spoiler_protection = tr_lower(arg) in ("ac", "aç", "on", "1", "true", "")
        return "Spor spoiler koruması aktif." if settings.spoiler_protection else "Spor spoiler koruması kapalı."
    if cmd == "tema":
        t_val = tr_lower(arg)
        if t_val in EYE_THEMES:
            set_state("eye_theme", t_val)
            save_settings_atomic()
            return f"Tema: {t_val}"
        return f"Geçerli temalar: {', '.join(EYE_THEMES.keys())}"
    if cmd in ("sistem", "durum"):
        return fetch_pc_system_stats()
    if cmd == "live":
        return live_mgr.stop() if get_state("live_active") else live_mgr.start()
    if cmd == "komuta":
        url_c = f"http://127.0.0.1:{HTTP_PORT}/command"
        if ENABLE_PC_CONTROL:
            webbrowser.open(url_c)
            return "Komuta merkezi tarayıcıda açıldı."
        return f"Komuta merkezi adresi: http://{get_local_ip()}:{HTTP_PORT}/command"
    if cmd == "yedek":
        return memory.export_encrypted_backup_zip()
    if cmd == "panik":
        set_state("silent_mode", True)
        set_state("voice_enabled", False)
        set_state("interrupt_speech", True)
        set_state("privacy_mode", True)
        with clip_lock:
            clip_history.clear()
        with scratchpad_lock:
            scratchpad_items.clear()
        copy_to_windows_clipboard("")
        return "Panik koruma aktif: Ses susturuldu, gizlilik açıldı, geçici notlar ve pano geçmişi temizlendi."
    if cmd == "ag_tara":
        if os.name == "nt":
            try:
                out = subprocess.check_output(["arp", "-a"], text=True, encoding="utf-8", errors="replace", timeout=6)
                devs = [f"{m.group(1)} ({m.group(2)})" for ln in out.splitlines() if (m := re.search(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]{17})\s+(dynamic|dinamik)", ln, re.I))]
                if devs:
                    return f"Yerel Ağ Cihazları ({len(devs)}): " + ", ".join(devs[:12])
            except Exception as e:
                return f"Ağ taraması hatası: {e}"
        return f"Yerel IP: {get_local_ip()}"
    if cmd == "spotify_sarki":
        return get_spotify_track()
    if cmd == "acik_pencereler":
        wins = list_open_windows_win()
        return "Açık Pencereler: " + (", ".join(wins[:15]) if wins else "Yok")
    if cmd == "ortam":
        return f"OS: {platform.system()} {platform.release()} ({platform.machine()}) | CPU: {os.cpu_count() or 1} çekirdek | Python: {platform.python_version()} | PID: {os.getpid()}"
    if cmd == "dosya_bilgi":
        fp = arg.strip().strip('"')
        if not fp or not os.path.exists(fp):
            return f"Dosya bulunamadı: {arg}"
        st = os.stat(fp)
        return f"Dosya [{os.path.basename(fp)}] -> {st.st_size} bayt | {datetime.fromtimestamp(st.st_mtime, TR_TZ).strftime('%d.%m.%Y %H:%M:%S')}"
    if cmd == "kod_ozet":
        fp = arg.strip().strip('"')
        if not fp or not os.path.exists(fp):
            return "Kullanım: /kod_ozet <dosya.py>"
        try:
            with open(fp, "r", encoding="utf-8", errors="replace") as f_in:
                src_t = f_in.read()
            tree = ast.parse(src_t)
            return f"[{os.path.basename(fp)}] -> Satır: {len(src_t.splitlines())} | Sınıf: {sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree))} | Fonksiyon: {sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))}"
        except Exception as e:
            return f"AST analiz hatası: {e}"
    if cmd == "json_incele":
        fp_j = arg.strip().strip('"')
        try:
            if fp_j and os.path.exists(fp_j):
                with open(fp_j, "r", encoding="utf-8") as f_in:
                    data = json.load(f_in)
            else:
                data = json.loads(arg)
            return f"Tip: {type(data).__name__} | Boyut: {len(data) if hasattr(data, '__len__') else 1}"
        except Exception as e:
            return f"Geçersiz JSON: {e}"
    if cmd == "csv_incele":
        fp = arg.strip().strip('"')
        if not fp or not os.path.exists(fp):
            return "Kullanım: /csv_incele <dosya.csv>"
        try:
            with open(fp, "r", encoding="utf-8", errors="replace", newline="") as f_in:
                rows = list(csv.reader(f_in))
            return f"CSV [{os.path.basename(fp)}] -> {max(0, len(rows) - 1)} satır, {len(rows[0]) if rows else 0} sütun"
        except Exception as e:
            return f"CSV okuma hatası: {e}"
    if cmd in ("telemetri", "govde_durum"):
        with telemetry_lock:
            t = dict(telemetry_data)
        return f"Gövde -> Bağlı:{t['body_connected']} | Pil:%{t['battery_pct']} ({t['battery_v']}V) | Mesafe:{t['distance_cm']}cm | Işık:{t['light_lux']}lx | Ambiyans:{t['ambient_sound']} | Binaural:{t['binaural_mode']}"
    if cmd == "istatistik":
        return memory.session_stats()
    if cmd == "komut_sayaci":
        top = sorted(command_stats.items(), key=lambda x: x[1], reverse=True)[:12]
        return "En Çok Kullanılanlar: " + (", ".join(f"/{k}({v})" for k, v in top) or "Yok")
    if cmd == "regex":
        p = arg.split("|", 1)
        if len(p) < 2:
            return "Kullanım: /regex <desen> | <metin>"
        try:
            m = re.findall(p[0].strip(), p[1].strip())
            return f"Eşleşme: {len(m)} | {m[:10]}"
        except re.error as e:
            return f"Geçersiz regex: {e}"
    if cmd == "renk":
        h = arg.strip().lstrip("#")
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        return f"HEX: #{h.lower()} | RGB: ({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)})" if re.fullmatch(r"[0-9a-fA-F]{6}", h) else "Kullanım: /renk #38bdf8"
    if cmd == "snippet":
        toks = arg.split(maxsplit=2)
        if not toks or toks[0] == "liste":
            return "Snippetlar: " + (", ".join(memory.kv_all("snippet").keys()) or "Yok")
        if toks[0] == "ekle" and len(toks) >= 3:
            memory.kv_set("snippet", toks[1], toks[2])
            return f"Snippet '{toks[1]}' kaydedildi."
        val = memory.kv_get("snippet", toks[0])
        if val is None:
            return f"Snippet '{toks[0]}' bulunamadı."
        copy_to_windows_clipboard(val)
        return f"Snippet [{toks[0]}] panoya kopyalandı."
    if cmd == "sablon":
        toks = arg.split(maxsplit=1)
        if not toks:
            return "Şablonlar: " + (", ".join(memory.kv_all("template").keys()) or "Yok")
        if len(toks) == 1:
            val = memory.kv_get("template", toks[0])
            if val is None:
                return f"'{toks[0]}' şablonu bulunamadı."
            copy_to_windows_clipboard(val)
            return f"'{toks[0]}' şablonu panoya kopyalandı."
        memory.kv_set("template", toks[0], toks[1].strip())
        return f"'{toks[0]}' şablonu kaydedildi."
    if cmd == "pano_gecmis":
        read_os_clipboard()
        with clip_lock:
            return "Son kopyalar: " + " | ".join(f"{i+1}:{x[:50]}" for i, x in enumerate(reversed(clip_history[-6:]))) if clip_history else "Pano geçmişi boş."
    if cmd == "pano_geri":
        idx = int(arg) if arg.isdigit() else 2
        with clip_lock:
            if len(clip_history) < idx:
                return "Yeterli pano kaydı yok."
            target = clip_history[-idx]
        copy_to_windows_clipboard(target)
        return f"{idx}. önceki pano kaydı geri yüklendi."
    if cmd == "pano_temizle":
        c_txt = read_os_clipboard()
        if not c_txt:
            return "Pano boş."
        cleaned = re.sub(r"[ \t]+", " ", re.sub(r"\r?\n+", " ", c_txt)).strip()
        copy_to_windows_clipboard(cleaned)
        return f"Pano temizlendi ({len(cleaned)} karakter)."
    if cmd == "pano_say":
        c_txt = read_os_clipboard()
        words = len(c_txt.split()) if c_txt else 0
        return f"Pano -> Satır: {len(c_txt.splitlines()) if c_txt else 0} | Kelime: {words} | Karakter: {len(c_txt)}"
    if cmd == "abonelik":
        toks = arg.split()
        if len(toks) >= 2 and toks[1].replace(",", ".").replace(".", "", 1).isdigit():
            return memory.subscription_op(toks[0], float(toks[1].replace(",", ".")), int(toks[2]) if len(toks) > 2 and toks[2].isdigit() else 1)
        return memory.subscription_op()
    if cmd == "alt_gorev":
        toks = arg.split(maxsplit=2)
        return memory.subtask_op(int(toks[0].lstrip("#")), toks[1] if len(toks) > 1 else "liste", toks[2] if len(toks) > 2 else "") if (toks and toks[0].lstrip("#").isdigit()) else "Kullanım: /alt_gorev <id> <ekle|liste|tamamla> [baslik]"
    if cmd == "izle_liste":
        toks = arg.split(maxsplit=2)
        return memory.reading_list_op("liste") if not toks else memory.reading_list_op(toks[0], toks[1] if len(toks) > 1 else "", toks[2] if len(toks) > 2 else "")
    if cmd == "karar_matrisi":
        p = arg.split("|", 1)
        opts = [x.strip() for x in p[0].split(",") if x.strip()]
        return f"Karar Matrisi -> Seçenekler: {', '.join(opts)}" if len(opts) >= 2 else "Kullanım: /karar_matrisi A, B | Kriter:3"
    if cmd == "celiski":
        return memory.check_contradiction(arg)
    if cmd == "kelime_analiz":
        return memory.vocab_stats()
    if cmd == "ritim_analizi":
        return memory.rhythm_stats()
    if cmd == "say":
        toks = arg.split()
        if not toks:
            return "Sayaçlar: " + (", ".join(f"{k}: {v}" for k, v in memory.kv_all("counter").items()) or "Yok")
        name_c, delta_s = tr_lower(toks[0]), (toks[1] if len(toks) > 1 else "+1")
        cur_v = int(memory.kv_get("counter", name_c) or "0")
        new_v = 0 if delta_s == "0" else cur_v + (int(delta_s) if delta_s.lstrip("+-").isdigit() else 1)
        memory.kv_set("counter", name_c, str(new_v))
        return f"Sayaç '{name_c}': {new_v}"
    if cmd in ("komut_bul", "yardim_ekstra"):
        all_cmds = [f"/{c}" for c in get_all_commands_with_plugins()]
        if cmd == "yardim_ekstra" or not arg:
            return f"Tüm Komutlar ({len(all_cmds)} adet): " + ", ".join(all_cmds)
        q = tr_lower(arg.lstrip("/"))
        hits = [c for c in all_cmds if q in tr_lower(c)]
        return f"Eşleşen Komutlar ({len(hits)}): " + ", ".join(hits) if hits else f"'{arg}' ile eşleşen komut yok."
    if cmd == "alias":
        toks = arg.split(maxsplit=2)
        if len(toks) >= 3 and toks[0] == "ekle":
            custom_aliases[tr_lower(toks[1])] = toks[2]
            return f"Kısaltma '{toks[1]}' -> '{toks[2]}' eklendi."
        return "Kullanım: /alias ekle <kisa> <aciklama>"
    if cmd == "api_durum":
        with api_stats_lock:
            st_s = " | ".join(f"...{k}: {v['ok']} OK / {v['err']} Hata" for k, v in api_key_stats.items()) or "Henüz istek yok."
        return f"{ai_router.diagnostics()} | {st_s}"
    if cmd == "geri_al":
        with undo_lock:
            if not undo_stack:
                return "Geri alınacak son işlem yok."
            item = undo_stack.pop()
        if time.time() - item["ts"] > 120:
            return "Geri alma süresi (120 sn) dolmuş."
        if item["kind"] == "task_done":
            with memory.lock:
                memory.conn.execute("UPDATE tasks SET done = 0, done_at = NULL WHERE id = ?", (item["payload"]["id"],))
                memory.conn.commit()
            return f"Geri alındı: '{item['payload']['title']}' görevi tekrar açıldı."
        return "Son işlem geri alınamadı."
    if cmd == "gorev_ertele":
        toks = arg.split(maxsplit=1)
        return memory.postpone_task(toks[0], toks[1]) if len(toks) == 2 else "Kullanım: /gorev_ertele <#id|kelime> <yarin|YYYY-AA-GG>"
    if cmd == "not_sil":
        if not arg or not os.path.exists(QUICK_NOTES_FILE):
            return "Kullanım: /not_sil <kelime>"
        kw = tr_lower(arg)
        with open(QUICK_NOTES_FILE, "r", encoding="utf-8") as f_in:
            lines = f_in.readlines()
        kept = [ln for ln in lines if kw not in tr_lower(ln)]
        with open(QUICK_NOTES_FILE, "w", encoding="utf-8") as f_out:
            f_out.writelines(kept)
        return f"{len(lines) - len(kept)} not satırı silindi."
    if cmd == "sabitle":
        return memory.pin_message(arg.strip() or (get_state("last_reply") or ""))
    if cmd == "sabitler":
        return memory.list_pinned_messages()
    if cmd == "gecici":
        with scratchpad_lock:
            if not arg:
                return "Geçici Notlar: " + (" | ".join(scratchpad_items) if scratchpad_items else "Boş.")
            if tr_lower(arg) in ("temizle", "sil", "clear"):
                scratchpad_items.clear()
                return "Geçici notlar temizlendi."
            scratchpad_items.append(arg.strip())
            return f"Geçici bağlama eklendi ({len(scratchpad_items)} adet)."
    if cmd == "bilgi_duzenle":
        p = arg.split("|", 1)
        return memory.edit_fact(p[0], p[1]) if len(p) == 2 else "Kullanım: /bilgi_duzenle <eski> | <yeni>"
    if cmd == "sohbet_birlestir":
        toks = arg.split()
        return memory.merge_sessions(int(toks[0].lstrip("#")), int(toks[1].lstrip("#"))) if (len(toks) >= 2 and toks[0].lstrip("#").isdigit() and toks[1].lstrip("#").isdigit()) else "Kullanım: /sohbet_birlestir <kaynak_id> <hedef_id>"
    if cmd == "son_durum":
        return memory.last_status_snapshot()
    if cmd == "gun_ozeti_yaz":
        return memory.write_daily_digest()
    if cmd == "mikrofon_esik":
        if arg.isdigit():
            set_state("live_mic_threshold", max(200, min(4000, int(arg))))
            return f"Live mikrofon eşiği {get_state('live_mic_threshold')} olarak ayarlandı."
        return f"Mevcut mikrofon eşiği: {get_state('live_mic_threshold')}"
    if cmd == "ses_test":
        threading.Thread(target=speak, args=(f"Ses testi başarılı. Aktif profil {get_state('voice_profile')}.", True), daemon=True).start()
        return "Ses testi başlatıldı (konsol ve gunlukler/jarvis.log üzerinden [SPEAK]/[MIXER] satırlarını kontrol edebilirsin)."
    if cmd == "ekran_kopyala":
        if not HAS_PIL:
            return "Ekran kopyalama için Pillow kurulu değil (pip install pillow)."
        fp = os.path.join(SCREENSHOTS_DIR, f"ekran_{datetime.now(TR_TZ).strftime('%Y%m%d_%H%M%S')}.png")
        ImageGrab.grab().save(fp, format="PNG")
        copy_to_windows_clipboard(fp)
        return f"Ekran kaydedildi ve dosya yolu panoya kopyalandı: {fp}"
    if cmd == "pc_uyku":
        if tr_lower(arg) in ("iptal", "kapat", "dur", "cancel"):
            if _sleep_timer_obj:
                _sleep_timer_obj.cancel()
            _sleep_timer_obj = None
            _sleep_timer_end = 0.0
            return "PC uyku zamanlayıcısı iptal edildi."
        if arg.isdigit():
            mins = max(1, min(480, int(arg)))
            if _sleep_timer_obj:
                _sleep_timer_obj.cancel()

            def _do_sleep():
                if os.name == "nt":
                    ctypes.windll.powrprof.SetSuspendState(0, 1, 0)

            _sleep_timer_end = time.time() + mins * 60
            _sleep_timer_obj = threading.Timer(mins * 60, _do_sleep)
            _sleep_timer_obj.daemon = True
            _sleep_timer_obj.start()
            return f"Bilgisayar {mins} dakika sonra uyku moduna alınacak (/pc_uyku iptal)."
        return f"Uyku zamanlayıcısı aktif: {int((_sleep_timer_end - time.time()) // 60)} dk kaldı." if _sleep_timer_end > time.time() else "Kullanım: /pc_uyku <dakika|iptal>"
    if cmd == "ag_durum":
        return f"Yerel IP: {get_local_ip()} | Dış İnternet: {'Bağlı' if check_network_quick(timeout=1.5) else 'Yok'}"
    if cmd == "snapshot":
        from snapshot_mgr import create_snapshot, format_snapshots_report, rollback_snapshot
        toks = arg.split(maxsplit=1)
        sub = tr_lower(toks[0]) if toks else "liste"
        if sub in ("al", "olustur", "yeni", "create"):
            lbl = toks[1].strip() if len(toks) > 1 else "manual"
            meta = create_snapshot(label=lbl, reason="slash_command")
            return f"Snapshot alındı: {meta['id']} ({len(meta['files'])} dosya)."
        if sub in ("geri", "rollback", "restore"):
            sid = toks[1].strip() if len(toks) > 1 else None
            ok, msg = rollback_snapshot(sid)
            return ("✅ " if ok else "⚠️ ") + msg + (" (Değişikliklerin tam uygulanması için Jarvis'i yeniden başlat.)" if ok else "")
        return format_snapshots_report()

    matches = difflib.get_close_matches(cmd, get_all_commands_with_plugins(), n=3, cutoff=0.55)
    hint = f" Bunu mu demek istediniz: {', '.join('/' + m for m in matches)}?" if matches else " (/yardim yazabilirsin.)"
    return f"Bilinmeyen komut: /{cmd}.{hint}"


def _build_system_instruction(memory) -> str:
    summary, _ = memory.get_context_messages(limit=1)
    facts = memory.get_facts()
    rules = memory.get_rules()
    with scratchpad_lock:
        scratch_txt = " | ".join(scratchpad_items) if scratchpad_items else "Yok"
    style_map = {
        "kisa": "Çok kısa, en fazla 2 cümlelik net yanıt ver.",
        "detayli": "Adım adım, örnekli ve kapsamlı açıkla.",
        "maddeli": "Kısa numaralı maddeler halinde sırala.",
        "dengeli": "Doğal, net ve akıcı yanıt ver.",
    }
    lk = get_state("lang_lock") or "oto"
    lang_rule = "Sadece Türkçe yanıt ver." if lk == "tr" else ("Reply only in English." if lk == "en" else "Kullanıcının mesaj diline uyum sağla.")
    active_win = tr_lower(get_state("active_window_name") or "")
    code_hint = "\nKOD ODAK MODU: Kullanıcı şu an kod editöründe; yanıtları kısa, teknik ve doğrudan kod odaklı ver." if "visual studio code" in active_win or "pycharm" in active_win else ""
    flashcard_note = ""
    if get_state("flashcard_mode"):
        flashcard_note = (
            f"SÖZLÜ TEKRAR MODU AKTİF (Konu: {get_state('flashcard_topic')}). "
            "Doğruysa [DOGRU], yanlışsa [YANLIS] etiketiyle başla ve yeni soru sor.\n"
        )
    with telemetry_lock:
        persona_key = telemetry_data.get("persona_override", "")
    persona_line = f"\nAKTİF PERSONA: {CUSTOM_PERSONAS.get(persona_key, '')}" if persona_key else ""
    return (
        f"Adın {ASSISTANT_NAME}. Günlük sohbet, görev/hatırlatıcı, not, PC/sahne/medya, hava/GS/F1, "
        "ders notları RAG, SM-2 tekrar ve kod analizi konularında yardımcı olan doğal bir asistansın.\n"
        f"{lang_rule}\n{flashcard_note}"
        f"YANIT STİLİ: {style_map.get(get_state('reply_style'), style_map['dengeli'])}\n"
        f"KİŞİSEL KURALLAR: {' | '.join(rules) if rules else 'Yok'}\n"
        f"HAFIZA: {' | '.join(facts) if facts else 'Yok'}\n"
        f"GEÇİCİ OTURUM NOTU: {scratch_txt}\n"
        f"SOHBET ÖZETİ: {summary or 'Yeni sohbet'}"
        f"{code_hint}{persona_line}{get_neuro_engine(memory).prompt_directive()}"
    )


def process_user_message(
    user_text: str,
    memory,
    suite,
    live_mgr,
    tools: list,
    on_chunk: Optional[Callable[[str], None]] = None,
    stream_tts: bool = False,
) -> str:
    global _last_user_msg_sig
    clean_in = (user_text or "").strip()
    if not clean_in or clean_in in (".", "..", "..."):
        return ""
    now_t = time.time()
    if clean_in == _last_user_msg_sig[0] and (now_t - _last_user_msg_sig[1]) < 1.5:
        return ""
    _last_user_msg_sig = (clean_in, now_t)

    def _summarize_cb(prompt_txt: str) -> str:
        return ai_router.generate(prompt_txt, fast=True, timeout=10)

    with chat_lock:
        settings.msg_count += 1
        set_state("last_user_activity_ts", time.time())
        set_state("ui_busy", True)
        set_state("eye_mood", "dusunen")
        try:
            _vctx = build_voice_context_snapshot(                
                active_window=str(get_state("active_window_name") or ""),
                flashcard_mode=bool(get_state("flashcard_mode")),
                pomo_active=bool(getattr(suite, "pomo_timer", None)),
                gs_matchday=bool(get_state("gs_matchday")),
                last_reply=str(get_state("last_reply") or ""),
                active_tasks=[t["title"] for t in memory.get_tasks()[:5]],
            )
            _norm_in, _ctx_tag = normalize_voice_transcript(user_text, _vctx)
            if _ctx_tag and _norm_in:
                user_text = _norm_in
            off = handle_offline_command(user_text, memory, suite, live_mgr, tools=tools)
            if off is not None:
                memory.add_message("user", user_text, compress_cb=_summarize_cb)
                memory.add_message("model", off, compress_cb=_summarize_cb)
                return off

            if peek_pending_confirmation():
                low_c = tr_lower(clean_in)
                if low_c in ("evet", "onayla", "tamam", "olur"):
                    res_c = handle_offline_command("/onayla", memory, suite, live_mgr) or "Tamamlandı."
                    memory.add_message("user", user_text)
                    memory.add_message("model", res_c)
                    return res_c
                if low_c in ("hayır", "hayir", "iptal", "vazgeç"):
                    res_c = handle_offline_command("/iptal_onay", memory, suite, live_mgr) or "İptal edildi."
                    memory.add_message("user", user_text)
                    memory.add_message("model", res_c)
                    return res_c

            local_ans = try_local_intent(user_text, memory, suite, run_scene_fn=lambda k: run_scene(k, suite))
            if local_ans is not None:
                memory.add_message("user", user_text, compress_cb=_summarize_cb)
                memory.add_message("model", local_ans, compress_cb=_summarize_cb)
                return local_ans

            _, msgs = memory.get_context_messages(limit=10)
            sys_inst = _build_system_instruction(memory)
            contents = [types.Content(role=m["role"], parts=[types.Part.from_text(text=m["text"])]) for m in msgs if m["role"] in ("user", "model")]
            resolved_user_text = _apply_text_aliases(user_text)
            ts_now_str = datetime.now(TR_TZ).strftime("%d.%m.%Y %H:%M")
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=f"{resolved_user_text}\n[TR Zaman: {ts_now_str}]")]))

            low = tr_lower(clean_in)
            is_simple = len(low.split()) <= 5 and not any(w in low for w in ("ara", "görev", "hatırlat", "hava", "maç", "f1", "ekran", "not", "net", "pomo", "sahne", "kapat", "aç", "fatura", "kod", "link"))

            if on_chunk is not None and is_simple:
                cfg_s = types.GenerateContentConfig(system_instruction=sys_inst, temperature=0.6)
                full_parts: List[str] = []
                sent_buf = ""
                if stream_tts:
                    clear_tts_queue()
                    set_state("interrupt_speech", False)
                try:
                    for chunk_txt in ai_router.generate_stream(contents, config=cfg_s, fast=True):
                        full_parts.append(chunk_txt)
                        on_chunk(chunk_txt)
                        if stream_tts:
                            sent_buf += chunk_txt
                            m_end = re.search(r"([.!?])\s", sent_buf)
                            if m_end:
                                first_sent = sent_buf[:m_end.end()].strip()
                                sent_buf = sent_buf[m_end.end():]
                                if first_sent:
                                    enqueue_tts_sentence(first_sent)
                except Exception as stream_err:
                    err_note = f"\n[Akış kesildi: {stream_err}]"
                    if full_parts:
                        full_parts.append(err_note)
                        on_chunk(err_note)
                    else:
                        raise
                if stream_tts and sent_buf.strip():
                    enqueue_tts_sentence(sent_buf.strip())
                reply = _clean_cliche_reply("".join(full_parts).strip())
                set_state("last_reply", reply)
                memory.add_message("user", user_text, compress_cb=_summarize_cb)
                memory.add_message("model", reply, compress_cb=_summarize_cb)
                try:
                    get_neuro_engine(memory).observe_interaction(user_text, reply)
                except Exception:
                    pass
                return reply

            safe_tools = [fn for fn in tools if callable(fn) and getattr(fn, "__name__", "") != "<lambda>"]
            cfg = types.GenerateContentConfig(system_instruction=sys_inst, tools=safe_tools, temperature=0.5 if is_simple else 0.7)
            tool_map = {fn.__name__: fn for fn in safe_tools}
            tool_outputs: List[str] = []
            seen_calls = set()
            resp = ai_router.generate_raw(contents, config=cfg, fast=is_simple, timeout=8 if is_simple else 20)

            for _ in range(3):
                calls = getattr(resp, "function_calls", None) or []
                if not calls:
                    break
                model_parts, resp_parts, has_new = [], [], False
                for fc in calls:
                    args_dict = dict(fc.args or {})
                    sig = (fc.name, json.dumps(args_dict, sort_keys=True, ensure_ascii=False))
                    model_parts.append(types.Part.from_function_call(name=fc.name, args=args_dict))
                    if sig in seen_calls:
                        out_txt = "Bu araç aynı parametrelerle zaten çalıştırıldı."
                    else:
                        seen_calls.add(sig)
                        has_new = True
                        settings.tool_count += 1
                        fn = tool_map.get(fc.name)
                        try:
                            out_txt = str(fn(**args_dict)) if fn else "Bilinmeyen araç."
                        except Exception as ex:
                            out_txt = f"Araç hatası: {ex}"
                    tool_outputs.append(out_txt)
                    resp_parts.append(types.Part.from_function_response(name=fc.name, response={"result": out_txt}))

                cands = getattr(resp, "candidates", None) or []
                orig_content = getattr(cands[0], "content", None) if cands else None
                if orig_content is not None and getattr(orig_content, "parts", None):
                    contents.append(orig_content)
                else:
                    contents.append(types.Content(role="model", parts=model_parts))
                contents.append(types.Content(role="user", parts=resp_parts))
                if not has_new:
                    break
                resp = ai_router.generate_raw(contents, config=cfg, fast=is_simple, timeout=8 if is_simple else 20)

            reply = (getattr(resp, "text", None) or "").strip()
            if not reply:
                reply = "\n".join(tool_outputs).strip() or "Tamam, hallettim."
            reply = _clean_cliche_reply(reply)
            set_state("last_reply", reply)
            memory.add_message("user", user_text, compress_cb=_summarize_cb)
            memory.add_message("model", reply, compress_cb=_summarize_cb)
            try:
                get_neuro_engine(memory).observe_interaction(user_text, reply)
            except Exception:
                pass
            return reply
        except Exception as e:
            return f"Bağlantı/API hatası: {e} (Çevrimdışı komutlar için /yardim yazabilirsin.)"
        finally:
            set_state("eye_mood", "normal")
            set_state("ui_busy", False)
