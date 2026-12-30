# -*- coding: utf-8 -*-
"""İnternetsiz/kota dostu 0 ms yerel komut yönlendirici ve Ollama (gemma3:4b) fallback."""

import json
import urllib.request
from datetime import datetime
from typing import Optional

import settings


def try_local_intent(text: str, suite=None) -> Optional[str]:
    """Basit komutları LLM'e gitmeden 0 ms'de yerel olarak yanıtlar."""
    raw = (text or "").strip()
    t = settings.tr_lower(raw)
    if not t:
        return None

    if any(k in t for k in ("saat kaç", "saat kac")):
        return f"Saat {datetime.now().strftime('%H:%M')}."

    if "sessiz mod" in t or "sesi kapat" in t:
        settings.set_state("silent_mode", True)
        settings.set_state("voice_enabled", False)
        return "Sessiz mod açıldı."

    if "sesi aç" in t or "sesi ac" in t:
        settings.set_state("silent_mode", False)
        settings.set_state("voice_enabled", True)
        return "Ses açıldı."

    if suite is not None:
        if "pomo başlat" in t or "pomodoro başlat" in t:
            return suite.start_pomodoro(25, "Genel")
        if "pomo durdur" in t or "pomodoro durdur" in t:
            return suite.stop_pomodoro()

    if "gözler mutlu" in t or "gozler mutlu" in t:
        settings.set_state("eye_mood", "mutlu")
        return "Göz ifadesi mutlu yapıldı."

    if "gözler normal" in t or "gozler normal" in t:
        settings.set_state("eye_mood", "normal")
        return "Göz ifadesi normale döndürüldü."

    from profile_config import get_favorite_clubs as _gfc
    _clubs = [c.lower() for c in _gfc()]
    if any(k in t for k in ("canlı maç", "canli mac", "maç skoru", "mac skoru", "skor")) or any(f"{c} skor" in t for c in _clubs):
        try:
            from sports_live import fetch_gs_live_match
            m = fetch_gs_live_match(force=True)
            if m:
                return f"{m['home']} {m['home_score']}-{m['away_score']} {m['away']} ({m['minute'] or m['status']})"
            from profile_config import get_favorite_clubs as _gfc
            _cname = (_gfc() or ["takımın"])[0]
            return f"Şu an canlı {_cname} maçı görünmüyor."
        except Exception as exc:
            return f"Canlı skor kontrol edilemedi: {exc}"

    if any(k in t for k in ("kurulu oyun", "oyun listesi", "oyunlarımı göster", "oyunlarimi goster")):
        try:
            from game_launcher import list_installed_games
            games = [g for g in list_installed_games() if g.get("id") != "228980"]
            if not games:
                return "Şu an kurulu bir Steam veya Epic oyunu görünmüyor."
            lines = [f"- [{g['platform'].upper()}] {g['name']}" for g in games]
            return "Kurulu oyunlar:\n" + "\n".join(lines)
        except Exception as exc:
            return f"Oyun listesi alınamadı: {exc}"

    if t.endswith(" oyunu aç") or t.endswith(" oyununu aç") or t.endswith(" oyununu ac"):
        q = t.replace("oyununu aç", "").replace("oyununu ac", "").replace("oyunu aç", "").strip()
        if q:
            try:
                from game_launcher import launch_game
                _ok, msg = launch_game(q)
                return msg
            except Exception as exc:
                return f"Oyun başlatılamadı: {exc}"

    if t in ("/sabah", "sabah brifingi", "brifing", "günlük brifing", "gunluk brifing"):
        parts = []
        try:
            from google_briefing import build_google_briefing_section
            gb = build_google_briefing_section()
            if gb:
                parts.append(gb)
        except Exception:
            pass
        if not parts:
            return "Google brifingi için henüz credentials.json bulunmuyor. Yerel görev ve hava durumu özeti çalışmaya devam ediyor."
        return "Günlük Google Brifingi:\n\n" + "\n\n".join(parts)

    if t in ("müziği durdur", "muzigi durdur", "şarkıyı durdur", "sarkiyi durdur", "duraklat", "devam et", "müziği aç", "muzigi ac", "oynat"):
        try:
            from media_ctrl import media_action
            _ok, msg = media_action("play_pause")
            return msg
        except Exception as exc:
            return f"Medya kontrolü çalışmadı: {exc}"

    if t in ("sonraki şarkı", "sonraki sarki", "şarkıyı geç", "sarkiyi gec", "sonraki parça", "sonraki parca"):
        try:
            from media_ctrl import media_action
            _ok, msg = media_action("next")
            return msg
        except Exception as exc:
            return f"Medya kontrolü çalışmadı: {exc}"

    if t in ("önceki şarkı", "onceki sarki", "önceki parça", "onceki parca"):
        try:
            from media_ctrl import media_action
            _ok, msg = media_action("prev")
            return msg
        except Exception as exc:
            return f"Medya kontrolü çalışmadı: {exc}"

    if t in ("sesi yükselt", "sesi yukselt", "bilgisayar sesini aç", "bilgisayar sesini ac"):
        try:
            from media_ctrl import media_action
            _ok, msg = media_action("vol_up")
            return msg
        except Exception as exc:
            return f"Ses kontrolü çalışmadı: {exc}"

    if t in ("sesi kıs", "sesi kis", "sesi azalt"):
        try:
            from media_ctrl import media_action
            _ok, msg = media_action("vol_down")
            return msg
        except Exception as exc:
            return f"Ses kontrolü çalışmadı: {exc}"

    if t in ("sessize al", "bilgisayar sesini kapat", "mute"):
        try:
            from media_ctrl import media_action
            _ok, msg = media_action("mute")
            return msg
        except Exception as exc:
            return f"Ses kontrolü çalışmadı: {exc}"

    if any(k in t for k in ("sistem durumu", "pc durumu", "bilgisayar durumu", "ram kullanımı", "ram kullanimi", "cpu durumu", "pil durumu", "şarj durumu", "sarj durumu", "disk durumu")):
        try:
            from sys_monitor import format_system_report
            return format_system_report()
        except Exception as exc:
            return f"Sistem durumu alınamadı: {exc}"

    if t in ("panoyu oku", "panoda ne var", "kopyaladığım metin", "kopyaladigim metin", "pano özeti", "pano ozeti"):
        try:
            from clipboard_tools import summarize_clipboard_preview
            return summarize_clipboard_preview()
        except Exception as exc:
            return f"Pano okunamadı: {exc}"

    if t in ("panoyu temizle", "panoyu sil", "pano temizle"):
        try:
            from clipboard_tools import clear_clipboard
            _ok, msg = clear_clipboard()
            return msg
        except Exception as exc:
            return f"Pano temizlenemedi: {exc}"

    if t.startswith("telegrama gönder ") or t.startswith("telegrama gonder ") or t.startswith("telefona gönder ") or t.startswith("telefona gonder "):
        msg_body = raw.split(" ", 2)[-1].strip()
        try:
            from telegram_bridge import send_telegram_message
            _ok, res = send_telegram_message(msg_body)
            return res
        except Exception as exc:
            return f"Telegram hatası: {exc}"

    if t in ("ekranı kilitle", "ekrani kilitle", "pc kilitle", "bilgisayarı kilitle", "bilgisayari kilitle"):
        try:
            from power_ctrl import lock_screen
            _ok, msg = lock_screen()
            return msg
        except Exception as exc:
            return f"Kilit hatası: {exc}"

    if t in ("bilgisayarı uyut", "bilgisayari uyut", "uyku modu", "uyku moduna al"):
        try:
            from power_ctrl import sleep_pc
            _ok, msg = sleep_pc()
            return msg
        except Exception as exc:
            return f"Uyku hatası: {exc}"

    if t in ("çöp kutusunu boşalt", "cop kutusunu bosalt", "geri dönüşümü boşalt", "geri donusumu bosalt"):
        try:
            from power_ctrl import empty_recycle_bin
            _ok, msg = empty_recycle_bin()
            return msg
        except Exception as exc:
            return f"Çöp kutusu hatası: {exc}"

    if t in ("görev yöneticisini aç", "gorev yoneticisini ac", "görev yöneticisi", "gorev yoneticisi"):
        try:
            from power_ctrl import open_task_manager
            _ok, msg = open_task_manager()
            return msg
        except Exception as exc:
            return f"Görev Yöneticisi hatası: {exc}"

    if t.endswith(" aç") or t.endswith(" ac"):
        target = t[:-3].strip()
        if target:
            try:
                from quick_launcher import quick_open
                ok, msg = quick_open(target)
                if ok:
                    return msg
            except Exception:
                pass

    if t in ("masaüstünü göster", "masaustunu goster", "pencereleri gizle"):
        try:
            from window_ctrl import window_action
            _ok, msg = window_action("desktop")
            return msg
        except Exception as exc:
            return f"Pencere kontrolü çalışmadı: {exc}"

    if t in ("pencereyi küçült", "pencereyi kucult", "simge durumuna küçült", "simge durumuna kucult"):
        try:
            from window_ctrl import window_action
            _ok, msg = window_action("minimize")
            return msg
        except Exception as exc:
            return f"Pencere kontrolü çalışmadı: {exc}"

    if t in ("pencereyi büyüt", "pencereyi buyut", "tam ekran yap"):
        try:
            from window_ctrl import window_action
            _ok, msg = window_action("maximize")
            return msg
        except Exception as exc:
            return f"Pencere kontrolü çalışmadı: {exc}"

    if t in ("pencereyi kapat", "bu pencereyi kapat"):
        try:
            from window_ctrl import window_action
            _ok, msg = window_action("close")
            return msg
        except Exception as exc:
            return f"Pencere kontrolü çalışmadı: {exc}"

    if t in ("pencere değiştir", "pencere degistir", "diğer pencere", "diger pencere"):
        try:
            from window_ctrl import window_action
            _ok, msg = window_action("alt_tab")
            return msg
        except Exception as exc:
            return f"Pencere kontrolü çalışmadı: {exc}"

    if t in ("sayaçları göster", "sayaclari goster", "aktif sayaçlar", "aktif sayaclar", "sayaç durumu", "sayac durumu"):
        try:
            from timer_reminder import list_timers
            return list_timers()
        except Exception as exc:
            return f"Sayaç listesi alınamadı: {exc}"

    if any(k in t for k in ("dakika sonra", "dk sonra", "saniye sonra", "sn sonra", "saat sonra", "dakikalık sayaç", "dakikalik sayac", "saniyelik sayaç", "saniyelik sayac")):
        try:
            from timer_reminder import parse_and_start
            _ok, msg = parse_and_start(t)
            return msg
        except Exception as exc:
            return f"Sayaç başlatılamadı: {exc}"

    if any(k in t for k in ("ağ durumu", "ag durumu", "internet durumu", "ip adresim", "yerel ip", "wifi adı", "wifi adi", "ping at")):
        try:
            from net_tools import format_network_report
            return format_network_report()
        except Exception as exc:
            return f"Ağ durumu alınamadı: {exc}"

    if any(k in t for k in ("ekran görüntüsü al", "ekran goruntusu al", "ss al", "ekranı kaydet", "ekrani kaydet")):
        try:
            from screen_tools import take_screenshot
            _ok, msg = take_screenshot()
            return msg
        except Exception as exc:
            return f"Ekran görüntüsü hatası: {exc}"

    if any(k in t for k in ("ekran görüntüleri klasörü", "ekran goruntuleri klasoru", "ss klasörü", "ss klasoru")):
        try:
            from screen_tools import open_screenshots_folder
            _ok, msg = open_screenshots_folder()
            return msg
        except Exception as exc:
            return f"Klasör açılamadı: {exc}"

    if t.startswith("not al ") or t.startswith("not ekle "):
        body = raw.split(" ", 2)[-1].strip()
        try:
            from note_pad import add_note
            _ok, msg = add_note(body)
            return msg
        except Exception as exc:
            return f"Not kaydedilemedi: {exc}"

    if t in ("notlarım", "notlarim", "son notlar", "notları göster", "notlari goster"):
        try:
            from note_pad import list_recent_notes
            return list_recent_notes()
        except Exception as exc:
            return f"Notlar okunamadı: {exc}"

    if t.startswith("notlarda ara "):
        q = t[len("notlarda ara "):].strip()
        try:
            from note_pad import search_notes
            return search_notes(q)
        except Exception as exc:
            return f"Not araması çalışmadı: {exc}"

    if any(k in t for k in ("şu an ne yapıyorum", "su an ne yapiyorum", "neyle uğraşıyorum", "neyle ugrasiyorum", "aktif pencere", "ekran bağlamı", "ekran baglami")):
        try:
            from context_watcher import format_context_report
            return format_context_report()
        except Exception as exc:
            return f"Bağlam okunamadı: {exc}"

    if t in ("odak modunu aç", "odak modunu ac", "odak modu aç", "odak modu ac"):
        try:
            from context_watcher import set_focus_mode
            _ok, msg = set_focus_mode(True)
            return msg
        except Exception as exc:
            return f"Odak modu açılamadı: {exc}"

    if t in ("odak modunu kapat", "odak modu kapat"):
        try:
            from context_watcher import set_focus_mode
            _ok, msg = set_focus_mode(False)
            return msg
        except Exception as exc:
            return f"Odak modu kapatılamadı: {exc}"

    if t in ("rag indeksle", "dosyaları indeksle", "dosyalari indeksle", "bilgi tabanını güncelle", "bilgi tabanini guncelle"):
        try:
            from local_rag import index_folder
            _n, msg = index_folder()
            return msg
        except Exception as exc:
            return f"RAG indeksleme hatası: {exc}"

    if t.startswith("dosyalarda ara ") or t.startswith("bilgi tabanında ara ") or t.startswith("bilgi tabaninda ara "):
        q = t.split(" ara ", 1)[-1].strip()
        try:
            from local_rag import search_rag
            return search_rag(q)
        except Exception as exc:
            return f"RAG arama hatası: {exc}"

    if any(k in t for k in ("çalışma moduna geç", "calisma moduna gec", "çalışma modu", "calisma modu", "ders modu", "pomodoro başlat", "pomodoro baslat")):
        try:
            from macro_engine import run_study_mode
            return run_study_mode()
        except Exception as exc:
            return f"Çalışma modu hatası: {exc}"

    if any(k in t for k in ("mola moduna geç", "mola moduna gec", "mola modu", "kısa mola", "kisa mola")):
        try:
            from macro_engine import run_break_mode
            return run_break_mode()
        except Exception as exc:
            return f"Mola modu hatası: {exc}"

    if any(k in t for k in ("oyun moduna geç", "oyun moduna gec", "oyun modu")):
        try:
            from macro_engine import run_game_mode
            return run_game_mode()
        except Exception as exc:
            return f"Oyun modu hatası: {exc}"

    if any(k in t for k in ("kapanış rutini", "kapanis rutini", "çıkış rutini", "cikis rutini")):
        try:
            from macro_engine import run_shutdown_routine
            return run_shutdown_routine()
        except Exception as exc:
            return f"Kapanış rutini hatası: {exc}"

    if t in ("sesli dinleme durumu", "uyandırma durumu", "uyandirma durumu", "wake word durumu"):
        try:
            from wake_word import format_wake_status
            return format_wake_status()
        except Exception as exc:
            return f"Sesli uyandırma durumu alınamadı: {exc}"

    if t in ("uyandırma modunu aç", "uyandirma modunu ac", "sesli uyandırmayı aç", "sesli uyandirmayi ac"):
        try:
            from wake_word import set_wake_mode
            _ok, msg = set_wake_mode(True)
            return msg
        except Exception as exc:
            return f"Sesli uyandırma açılamadı: {exc}"

    if t in ("uyandırma modunu kapat", "uyandirma modunu kapat", "sesli uyandırmayı kapat", "sesli uyandirmayi kapat"):
        try:
            from wake_word import set_wake_mode
            _ok, msg = set_wake_mode(False)
            return msg
        except Exception as exc:
            return f"Sesli uyandırma kapatılamadı: {exc}"

    if t in ("telemetri", "tam durum", "genel durum", "özet durum", "ozet durum"):
        try:
            from telemetry_api import collect_telemetry
            d = collect_telemetry()
            s = d.get("system", {})
            c = d.get("context", {})
            w = "açık" if d.get("wake_listening") else "kapalı"
            return (
                "Genel Telemetri Özeti:\n"
                f"- CPU/RAM/Pil: {s.get('cpu', '-')} | {s.get('ram', '-')} | {s.get('battery', '-')}\n"
                f"- Aktif pencere: {c.get('title', '-')} ({c.get('category', '-')})\n"
                f"- Odak modu: {c.get('focus_mode', 'kapalı')} | Sesli uyandırma: {w}\n"
                f"- Sayaçlar: {d.get('timers', '-')}"
            )
        except Exception as exc:
            return f"Telemetri alınamadı: {exc}"

    if t.startswith("planla:") or t.startswith("hedef:") or t.startswith("görev planla ") or t.startswith("gorev planla "):
        goal = t.split(":", 1)[-1].strip() if ":" in t else t.split(" ", 2)[-1].strip()
        try:
            from autonomous_planner import execute_goal
            return execute_goal(goal)
        except Exception as exc:
            return f"Otonom planlayıcı hatası: {exc}"

    # Doğal dil (NLU) katmanı — sabit komutlara uymayan Türkçe cümleleri yakalar
    try:
        from nlu_engine import dispatch_nlu
        _nlu_res = dispatch_nlu(t)
        if _nlu_res:
            return _nlu_res
    except Exception:
        pass

    if t in ("zamanlayıcı durumu", "zamanlayici durumu", "görev zamanlayıcı", "gorev zamanlayici", "cron durumu"):
        try:
            from cron_scheduler import format_scheduler_status
            return format_scheduler_status()
        except Exception as exc:
            return f"Zamanlayıcı durumu alınamadı: {exc}"

    if t in ("zamanlayıcıyı aç", "zamanlayiciyi ac", "zamanlayıcı aç", "zamanlayici ac"):
        try:
            from cron_scheduler import set_scheduler_mode
            return set_scheduler_mode(True)[1]
        except Exception as exc:
            return f"Zamanlayıcı başlatılamadı: {exc}"

    if t in ("zamanlayıcıyı kapat", "zamanlayiciyi kapat", "zamanlayıcı kapat", "zamanlayici kapat"):
        try:
            from cron_scheduler import set_scheduler_mode
            return set_scheduler_mode(False)[1]
        except Exception as exc:
            return f"Zamanlayıcı durdurulamadı: {exc}"

    if any(k in t for k in ("proje haritası", "proje haritasi", "mimari harita", "hata analizi", "kod analizi")):
        try:
            from workspace_graph import format_workspace_report
            return format_workspace_report()
        except Exception as exc:
            return f"Proje haritası çıkarılamadı: {exc}"

    if any(k in t for k in ("olay yolu", "event bus", "sinir sistemi durumu", "bus durumu")):
        try:
            from event_bus import format_bus_status
            return format_bus_status()
        except Exception as exc:
            return f"Olay yolu durumu alınamadı: {exc}"

    if t.startswith("swarm:") or t.startswith("ajanlar:") or t.startswith("çoklu ajan:") or t.startswith("coklu ajan:"):
        goal = t.split(":", 1)[-1].strip()
        try:
            from agent_swarm import run_swarm
            return run_swarm(goal)
        except Exception as exc:
            return f"Swarm koordinasyon hatası: {exc}"

    if t in ('canlı indeks durumu', 'canli indeks durumu', 'dosya izleyici durumu', 'live indexer durumu'):
        try:
            from live_indexer import format_indexer_status
            return format_indexer_status()
        except Exception as exc:
            return f'Canlı indeks durumu alınamadı: {exc}'

    if t in ('canlı indeks aç', 'canli indeks ac', 'dosya izleyici aç', 'dosya izleyici ac'):
        try:
            from live_indexer import set_live_indexer
            return set_live_indexer(True)[1]
        except Exception as exc:
            return f'Canlı izleyici başlatılamadı: {exc}'

    if t in ('canlı indeks kapat', 'canli indeks kapat', 'dosya izleyici kapat'):
        try:
            from live_indexer import set_live_indexer
            return set_live_indexer(False)[1]
        except Exception as exc:
            return f'Canlı izleyici durdurulamadı: {exc}'

    if any(k in t for k in ('robot köprü', 'robot kopru', 'esp32 durum', 'oled durum', 'robot bridge')):
        try:
            from robot_bridge import format_robot_bridge_status
            return format_robot_bridge_status()
        except Exception as exc:
            return f'Robot köprüsü durumu alınamadı: {exc}'

    if any(k in t for k in ("kod doktoru", "self coder", "kendi kendini kontrol et", "oto teşhis", "oto teshis")):
        try:
            from self_coder import scan_all_python
            return scan_all_python()
        except Exception as exc:
            return f"Kod doktoru hatası: {exc}"

    if t.startswith("doktor:"):
        fname = t.split(":", 1)[-1].strip()
        try:
            from pathlib import Path
            from self_coder import diagnose_file, strip_bom_if_needed
            fp = Path(fname)
            if not fp.is_file():
                return f"Dosya bulunamadı: {fname}"
            d = diagnose_file(fp)
            _fixed, fmsg = strip_bom_if_needed(fp)
            return f"Doktor ({fp.name}): ok={d['ok']} | hatalar={d['errors']} | uyarilar={d['warnings']} | {fmsg}"
        except Exception as exc:
            return f"Doktor hatası: {exc}"

    if any(k in t for k in ("bilgi grafiği", "bilgi grafigi", "memory graph", "grafik durumu")):
        try:
            from memory_graph import format_graph_status
            return format_graph_status()
        except Exception as exc:
            return f"Bilgi grafiği durumu alınamadı: {exc}"

    if t.startswith("hatırla:") or t.startswith("hatirla:"):
        body = raw.split(":", 1)[-1].strip()
        parts = [x.strip() for x in body.split("|")]
        if len(parts) == 3:
            try:
                from memory_graph import add_edge
                return add_edge(parts[0], parts[1], parts[2])[1]
            except Exception as exc:
                return f"Bilgi grafiğine eklenemedi: {exc}"
        return "Format: hatırla: özne | ilişki | nesne"

    if t.startswith("grafikte ara:") or t.startswith("grafikte ara "):
        q = t.split(":", 1)[-1].strip() if ":" in t else t[len("grafikte ara "):].strip()
        try:
            from memory_graph import query_graph
            return query_graph(q)
        except Exception as exc:
            return f"Bilgi grafiği araması çalışmadı: {exc}"

    if any(k in t for k in ("vision durumu", "ekran operatörü", "ekran operatoru", "fare konumu", "görsel otomasyon")):
        try:
            from vision_operator import format_vision_status
            return format_vision_status()
        except Exception as exc:
            return f"Vision operatörü durumu alınamadı: {exc}"

    if any(k in t for k in ("mesh durumu", "ağ düğümü", "ag dugumu", "dağıtık beyin", "dagitik beyin", "lan durumu")):
        try:
            from mesh_node import format_mesh_status
            return format_mesh_status()
        except Exception as exc:
            return f"Mesh düğümü durumu alınamadı: {exc}"

    if any(k in t for k in ("korteks", "cortex", "karar motoru", "durum skoru", "odak skoru")):
        try:
            from cortex_engine import format_cortex_report
            return format_cortex_report()
        except Exception as exc:
            return f"Korteks raporu alınamadı: {exc}"

    if any(k in t for k in ("anlamsal hafıza", "anlamsal hafiza", "semantic memory", "vektör hafıza", "vektor hafiza")):
        try:
            from semantic_memory import format_semantic_status
            return format_semantic_status()
        except Exception as exc:
            return f"Anlamsal hafıza durumu alınamadı: {exc}"

    if t.startswith("anlamsal kaydet:"):
        body = raw.split(":", 1)[-1].strip()
        try:
            from semantic_memory import add_memory
            return add_memory(body)[1]
        except Exception as exc:
            return f"Anlamsal kayıt hatası: {exc}"

    if t.startswith("anlamsal ara:") or t.startswith("anlamsal ara "):
        q = t.split(":", 1)[-1].strip() if ":" in t else t[len("anlamsal ara "):].strip()
        try:
            from semantic_memory import search_semantic
            return search_semantic(q)
        except Exception as exc:
            return f"Anlamsal arama hatası: {exc}"

    if any(k in t for k in ("güvenlik duvarı", "guvenlik duvari", "policy durumu", "yetki denetimi", "audit log")):
        try:
            from policy_guard import format_policy_status
            return format_policy_status()
        except Exception as exc:
            return f"Policy Guard durumu alınamadı: {exc}"

    if t.startswith("denetim:") or t.startswith("izin kontrol:"):
        act = t.split(":", 1)[-1].strip()
        try:
            from policy_guard import check_permission
            d = check_permission(act, source="local_router")
            return f"Yetki Denetimi -> {d['label']} | Onay gerekli mi: {'Evet' if d['needs_confirm'] else 'Hayır'}"
        except Exception as exc:
            return f"Yetki denetimi hatası: {exc}"

    if any(k in t for k in ("kokpit aç", "kokpit ac", "kokpit başlat", "kokpit baslat", "cockpit aç", "cockpit hud")):
        try:
            from cockpit_hud import start_hud
            return start_hud(open_browser=True)[1]
        except Exception as exc:
            return f"Kokpit HUD açılamadı: {exc}"

    if any(k in t for k in ("kokpit durumu", "hud durumu")):
        try:
            from cockpit_hud import format_hud_status
            return format_hud_status()
        except Exception as exc:
            return f"Kokpit HUD durumu alınamadı: {exc}"

    if any(k in t for k in ("alışkanlık raporu", "aliskanlik raporu", "habit oracle", "alışkanlık durumu", "aliskanlik durumu")):
        try:
            from habit_oracle import format_habit_report
            return format_habit_report()
        except Exception as exc:
            return f"Alışkanlık raporu alınamadı: {exc}"

    if any(k in t for k in ("alışkanlık tahmini", "aliskanlik tahmini", "öngörü", "ongoru", "şimdi ne yapardım")):
        try:
            from habit_oracle import format_habit_prediction
            return format_habit_prediction()
        except Exception as exc:
            return f"Alışkanlık tahmini alınamadı: {exc}"

    if t.startswith("alışkanlık kaydet:") or t.startswith("aliskanlik kaydet:"):
        act = t.split(":", 1)[-1].strip()
        try:
            from habit_oracle import record_activity
            return record_activity(act)[1]
        except Exception as exc:
            return f"Alışkanlık kaydedilemedi: {exc}"

    if any(k in t for k in ("zaman makinesi", "time machine", "snapshot listesi", "snapshot durumu")):
        try:
            from time_machine import format_tm_status
            return format_tm_status()
        except Exception as exc:
            return f"Zaman makinesi durumu alınamadı: {exc}"

    if t.startswith("snapshot:"):
        lbl = raw.split(":", 1)[-1].strip()
        try:
            from time_machine import create_snapshot
            return create_snapshot(lbl)[1]
        except Exception as exc:
            return f"Snapshot hatası: {exc}"

    if t.startswith("diff:"):
        q = t.split(":", 1)[-1].strip()
        try:
            from time_machine import diff_snapshot
            return diff_snapshot(q)
        except Exception as exc:
            return f"Diff hatası: {exc}"

    if t.startswith("rollback:"):
        q = t.split(":", 1)[-1].strip()
        try:
            from time_machine import rollback_snapshot
            return rollback_snapshot(q)[1]
        except Exception as exc:
            return f"Rollback hatası: {exc}"

    if any(k in t for k in ("ses tonu", "voice persona", "ses profili", "ses durumu")):
        try:
            from voice_persona import format_voice_status
            return format_voice_status()
        except Exception as exc:
            return f"Ses profili alınamadı: {exc}"

    if t.startswith("simüle et:") or t.startswith("simule et:") or t.startswith("dry-run:") or t.startswith("sandbox:"):
        cmd = t.split(":", 1)[-1].strip()
        try:
            from sandbox_sim import format_simulation
            return format_simulation(cmd)
        except Exception as exc:
            return f"Simülasyon hatası: {exc}"

    if any(k in t for k in ("kara kutu", "flight recorder", "trace raporu", "performans izi", "iz kaydi", "iz kaydı")):
        try:
            from flight_recorder import format_flight_report
            return format_flight_report()
        except Exception as exc:
            return f"Flight Recorder raporu alınamadı: {exc}"

    if any(k in t for k in ("memos", "mem_os", "hafıza katmanı", "hafiza katmani", "çekirdek bellek durumu")):
        try:
            from mem_os import format_memos_status
            return format_memos_status()
        except Exception as exc:
            return f"MemOS durumu alınamadı: {exc}"

    if t.startswith("çekirdek bellek:") or t.startswith("cekirdek bellek:"):
        body = raw.split(":", 1)[-1].strip()
        try:
            from mem_os import write_tier
            return write_tier("core", body)[1]
        except Exception as exc:
            return f"Core bellek hatası: {exc}"

    if t.startswith("çalışma belleği:") or t.startswith("calisma bellegi:"):
        body = raw.split(":", 1)[-1].strip()
        try:
            from mem_os import write_tier
            return write_tier("working", body)[1]
        except Exception as exc:
            return f"Working bellek hatası: {exc}"

    if any(k in t for k in ("hafıza sıkıştır", "hafiza sikistir", "memos compact")):
        try:
            from mem_os import compact_working_to_archival
            return compact_working_to_archival()[1]
        except Exception as exc:
            return f"Hafıza sıkıştırma hatası: {exc}"

    if any(k in t for k in ("akış listesi", "akis listesi", "workflow durumu", "dag durumu", "iş akışı")):
        try:
            from workflow_dag import format_workflow_status
            return format_workflow_status()
        except Exception as exc:
            return f"Workflow DAG durumu alınamadı: {exc}"

    if t.startswith("akış çalıştır:") or t.startswith("akis calistir:") or t.startswith("workflow:"):
        wf_name = t.split(":", 1)[-1].strip() or "sistem_check"
        try:
            from workflow_dag import run_workflow
            return run_workflow(wf_name)
        except Exception as exc:
            return f"Workflow çalıştırma hatası: {exc}"

    if any(k in t for k in ("react durumu", "react status", "react raporu")):
        try:
            from react_loop import format_react_status
            return format_react_status()
        except Exception as exc:
            return f"ReAct durumu alınamadı: {exc}"

    if t.startswith("react:") or t.startswith("öz-eleştiri:") or t.startswith("oz-elestiri:"):
        goal = t.split(":", 1)[-1].strip()
        try:
            from react_loop import run_react
            return run_react(goal)
        except Exception as exc:
            return f"ReAct döngüsü hatası: {exc}"

    if any(k in t for k in ("code runner", "kod çalıştırıcı durumu", "sandbox durumu")):
        try:
            from code_runner import format_runner_status
            return format_runner_status()
        except Exception as exc:
            return f"Code Runner durumu alınamadı: {exc}"

    if t.startswith("kod çalıştır:") or t.startswith("kod calistir:") or t.startswith("py:"):
        code = raw.split(":", 1)[-1].strip()
        try:
            from code_runner import run_safe_python
            return run_safe_python(code)
        except Exception as exc:
            return f"Kod çalıştırma hatası: {exc}"

    if any(k in t for k in ("mcp durumu", "mcp bridge", "mcp köprüsü", "mcp koprusu", "araç listesi")):
        try:
            from mcp_bridge import format_mcp_status
            return format_mcp_status()
        except Exception as exc:
            return f"MCP Bridge durumu alınamadı: {exc}"

    if any(k in t for k in ("kalp atışı başlat", "kalp atisi baslat", "hyper loop başlat")):
        try:
            from hyper_loop import start_loop
            return start_loop()
        except Exception as exc:
            return f"Kalp atışı başlatılamadı: {exc}"

    if any(k in t for k in ("kalp atışı durdur", "kalp atisi durdur", "hyper loop durdur")):
        try:
            from hyper_loop import stop_loop
            return stop_loop()
        except Exception as exc:
            return f"Kalp atışı durdurulamadı: {exc}"

    if any(k in t for k in ("kalp atışı", "kalp atisi", "hyper loop", "nabız", "nabiz")):
        try:
            from hyper_loop import format_loop_status
            return format_loop_status()
        except Exception as exc:
            return f"Kalp atışı durumu alınamadı: {exc}"

    if any(k in t for k in ("paketle", "sürüm paketi", "surum paketi", "release builder", "release al")):
        try:
            from release_builder import build_release
            return build_release(create_zip=True)
        except Exception as exc:
            return f"Release paketleme hatası: {exc}"

    if any(k in t for k in ("auto architect", "mimari rapor", "büyük dosyalar", "buyuk dosyalar")):
        try:
            from auto_architect import format_architect_report
            return format_architect_report()
        except Exception as exc:
            return f"Auto Architect raporu alınamadı: {exc}"

    if t.startswith("bölme planı:") or t.startswith("bolme plani:") or t.startswith("split plan:"):
        fname = t.split(":", 1)[-1].strip() or "services.py"
        try:
            from auto_architect import plan_split
            return plan_split(fname)
        except Exception as exc:
            return f"Bölme planı hatası: {exc}"

    if any(k in t for k in ("cluster sync", "görev kuyruğu", "gorev kuyrugu", "cihaz kuyruğu")):
        try:
            from cluster_sync import format_cluster_status
            return format_cluster_status()
        except Exception as exc:
            return f"Cluster Sync durumu alınamadı: {exc}"

    if t.startswith("kuyruğa ekle:") or t.startswith("kuyruga ekle:"):
        cmd = t.split(":", 1)[-1].strip()
        try:
            from cluster_sync import enqueue_task
            return enqueue_task(cmd, device="pc")[1]
        except Exception as exc:
            return f"Kuyruk hatası: {exc}"

    if any(k in t for k in ("sessiz hata", "silent error", "hata avcısı", "hata avcisi")):
        try:
            from silent_error_hunter import format_hunter_report
            return format_hunter_report()
        except Exception as exc:
            return f"Silent Error Hunter hatası: {exc}"

    if any(k in t for k in ("delta al", "delta sync", "delta paket", "fark paketi")):
        try:
            from delta_sync import build_delta_zip
            return build_delta_zip(update_manifest=True)
        except Exception as exc:
            return f"Delta Sync hatası: {exc}"

    if any(k in t for k in ("delta durumu", "drive fark")):
        try:
            from delta_sync import format_delta_status
            return format_delta_status()
        except Exception as exc:
            return f"Delta durumu hatası: {exc}"

    if any(k in t for k in ("ekranı tara", "ekrani tara", "screen brain", "panodaki hata")):
        try:
            from screen_brain import scan_screen_context
            return scan_screen_context()
        except Exception as exc:
            return f"Screen Brain hatası: {exc}"

    if any(k in t for k in ("eklenti yenile", "plugin reload", "plugin forge", "eklenti durumu")):
        try:
            from plugin_forge import reload_plugins
            return reload_plugins()
        except Exception as exc:
            return f"Plugin Forge hatası: {exc}"

    if any(k in t for k in ("odak modu başlat", "odak modu baslat", "focus başlat", "focus baslat")):
        try:
            from focus_shield import start_focus
            return start_focus()
        except Exception as exc:
            return f"Focus Shield başlatma hatası: {exc}"

    if any(k in t for k in ("odak modu durdur", "focus durdur")):
        try:
            from focus_shield import stop_focus
            return stop_focus()
        except Exception as exc:
            return f"Focus Shield durdurma hatası: {exc}"

    if any(k in t for k in ("odak modu", "focus shield", "focus durumu")):
        try:
            from focus_shield import format_focus_status
            return format_focus_status()
        except Exception as exc:
            return f"Focus Shield durumu hatası: {exc}"

    if any(k in t for k in ("çelişki kontrol", "celiski kontrol", "fact checker", "hafıza çelişki")):
        try:
            from fact_checker import check_memory_conflicts
            return check_memory_conflicts()
        except Exception as exc:
            return f"Fact Checker hatası: {exc}"

    if any(k in t for k in ("kısayol kontrol", "kisayol kontrol", "quick hotkey", "hotkey")):
        try:
            from quick_hotkey import test_register_hotkey
            return test_register_hotkey()
        except Exception as exc:
            return f"Quick Hotkey hatası: {exc}"

    if any(k in t for k in ("doküman üret", "dokuman uret", "doc forge", "readme üret", "readme uret")):
        try:
            from doc_forge import generate_docs
            return generate_docs()
        except Exception as exc:
            return f"Doc Forge hatası: {exc}"

    if any(k in t for k in ("exe kontrol", "exe preflight", "pyinstaller kontrol")):
        try:
            from exe_preflight import run_preflight
            return run_preflight(write_spec=True)
        except Exception as exc:
            return f"EXE Preflight hatası: {exc}"

    if any(k in t for k in ("günlük özet", "gunluk ozet", "daily digest")):
        try:
            from daily_digest import build_daily_digest
            return build_daily_digest()
        except Exception as exc:
            return f"Daily Digest hatası: {exc}"

    if any(k in t for k in ("ayarlar", "config durumu", "config manager")):
        try:
            from config_manager import format_config_status
            return format_config_status()
        except Exception as exc:
            return f"Config Manager hatası: {exc}"

    if any(k in t for k in ("sağlık skoru", "saglik skoru", "health check", "sistem checkup", "check-up")):
        try:
            from health_check import run_health_check
            return run_health_check()
        except Exception as exc:
            return f"Health Check hatası: {exc}"

    if any(k in t for k in ("makro listesi", "kısayol listesi", "kisayol listesi", "command alias")):
        try:
            from command_alias import format_aliases
            return format_aliases()
        except Exception as exc:
            return f"Command Alias hatası: {exc}"

    if t.startswith("makro:"):
        name = t.split(":", 1)[-1].strip()
        try:
            from command_alias import run_alias
            return run_alias(name)
        except Exception as exc:
            return f"Makro hatası: {exc}"

    if any(k in t for k in ("ram durumu", "kaynak durumu", "resource guard")):
        try:
            from resource_guard import format_resource_report
            return format_resource_report()
        except Exception as exc:
            return f"Resource Guard hatası: {exc}"

    if any(k in t for k in ("yedek doğrula", "yedek dogrula", "backup verifier", "zip kontrol")):
        try:
            from backup_verifier import verify_latest_backup
            return verify_latest_backup()
        except Exception as exc:
            return f"Backup Verifier hatası: {exc}"

    if any(k in t for k in ("pano geçmişi", "pano gecmisi", "clipboard history")):
        try:
            from clipboard_history import search_history
            return search_history()
        except Exception as exc:
            return f"Clipboard History hatası: {exc}"

    if any(k in t for k in ("panoyu kaydet", "pano kaydet")):
        try:
            from clipboard_history import capture_current
            return capture_current()
        except Exception as exc:
            return f"Pano kayıt hatası: {exc}"

    if any(k in t for k in ("zamanlayıcı", "zamanlayici", "task scheduler", "planlı görev")):
        try:
            from task_scheduler import format_scheduler_status
            return format_scheduler_status()
        except Exception as exc:
            return f"Task Scheduler hatası: {exc}"

    if t.startswith("not al:") or t.startswith("not kaydet:"):
        body = raw.split(":", 1)[-1].strip()
        try:
            from note_vault import add_note
            return add_note(body)
        except Exception as exc:
            return f"Note Vault hatası: {exc}"

    if t.startswith("not ara:"):
        q = t.split(":", 1)[-1].strip()
        try:
            from note_vault import search_notes
            return search_notes(q)
        except Exception as exc:
            return f"Note Vault arama hatası: {exc}"

    if any(k in t for k in ("net watchdog", "port durumu")):
        try:
            from net_watchdog import format_net_status
            return format_net_status()
        except Exception as exc:
            return f"Net Watchdog hatası: {exc}"

    if any(k in t for k in ("hız testi", "hiz testi", "perf profiler", "performans ölç")):
        try:
            from perf_profiler import benchmark_probes
            return benchmark_probes()
        except Exception as exc:
            return f"Perf Profiler hatası: {exc}"

    if any(k in t for k in ("klasör izle", "klasor izle", "file watcher", "plugin kontrol")):
        try:
            from file_watcher import check_changes
            return check_changes("plugins")
        except Exception as exc:
            return f"File Watcher hatası: {exc}"

    if any(k in t for k in ("alışkanlık", "aliskanlik", "seri durumu", "habit tracker")):
        try:
            from habit_tracker import format_habits_status
            return format_habits_status()
        except Exception as exc:
            return f"Habit Tracker hatası: {exc}"

    if t.startswith("hesapla:"):
        expr = raw.split(":", 1)[-1].strip()
        try:
            from quick_calc import calc_expression
            return calc_expression(expr)
        except Exception as exc:
            return f"Quick Calc hatası: {exc}"

    if any(k in t for k in ("gizli tarama", "secret scan", "token kontrol", "sızıntı tara")):
        try:
            from secret_scanner import scan_secrets
            return scan_secrets()
        except Exception as exc:
            return f"Secret Scanner hatası: {exc}"

    if any(k in t for k in ("ortam doktoru", "env doctor", "python ortam")):
        try:
            from env_doctor import run_env_doctor
            return run_env_doctor()
        except Exception as exc:
            return f"Env Doctor hatası: {exc}"

    return None


def ask_ollama_fallback(prompt: str, model: str = "gemma3:4b", timeout: int = 20) -> Optional[str]:
    """İnternet/API kotası bittiğinde yerel Ollama üzerinden yanıt üretir."""
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data.get("response", "")).strip() or None
    except Exception as exc:
        settings.log_event(f"[LOCAL-ROUTER] Ollama fallback hatası: {exc}")
    return None


# Döngüsel importları önlemek için intent_bus kaydı
try:
    from intent_bus import register_intent_handler as _reg_intent_handler
    _reg_intent_handler(try_local_intent)
except Exception:
    pass
