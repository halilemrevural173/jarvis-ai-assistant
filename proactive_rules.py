# -*- coding: utf-8 -*-
"""Proaktif asistan, canlı GS maç, F1 yarış ve brifing kuralları."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Set


class ProactiveRuleEngine:
    def __init__(self):
        self._fired_today: Dict[str, str] = {}
        self._fired_events: Set[str] = set()
        self._last_match_snapshot: Dict[str, Dict[str, Any]] = {}
        self._last_f1_snapshot: Dict[str, Dict[str, Any]] = {}

    def evaluate(
        self,
        now: Optional[datetime] = None,
        pomo_remaining_sec: Optional[int] = None,
        gs_match_in_min: Optional[int] = None,
        pending_reviews: int = 0,
        live_match: Optional[Dict[str, Any]] = None,
        f1_session: Optional[Dict[str, Any]] = None,
        briefing_ready: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        now = now or datetime.now()
        today = now.strftime("%Y-%m-%d")
        alerts: List[Dict[str, Any]] = []

        def emit_once_daily(key: str, title: str, message: str, level: str = "info", speak: bool = False, mood: str = ""):
            if self._fired_today.get(key) == today:
                return
            self._fired_today[key] = today
            alerts.append({"key": key, "title": title, "message": message, "level": level, "speak": speak, "mood": mood})

        def emit_event_once(event_key: str, title: str, message: str, level: str = "info", speak: bool = True, mood: str = ""):
            if event_key in self._fired_events:
                return
            self._fired_events.add(event_key)
            alerts.append({"key": event_key, "title": title, "message": message, "level": level, "speak": speak, "mood": mood})

        # 1. Pomodoro
        if pomo_remaining_sec is not None and pomo_remaining_sec <= 0:
            emit_once_daily("pomo_done", "Pomodoro Bitti", "Kısa bir mola zamanı.", "ok", speak=True, mood="mutlu")

        # 2. Maç öncesi 30 dk uyarısı
        if gs_match_in_min is not None and 0 < gs_match_in_min <= 30:
            from profile_config import get_favorite_clubs as _gfc
            _club = (_gfc() or ["Favori takımının"])[0]
            emit_once_daily("team_soon", "Maç Yaklaşıyor", f"{_club} maçına {gs_match_in_min} dakika kaldı.", "info", speak=True, mood="mutlu")

        # 3. Akşam tekrar kartları
        if now.hour >= 21 and pending_reviews > 0:
            emit_once_daily("evening_review", "Akşam Tekrarı", f"{pending_reviews} bekleyen tekrar kartın var.", "warn", speak=True, mood="normal")

        # 4. Sabah / Akşam brifingi
        if briefing_ready:
            if 7 <= now.hour < 11:
                emit_once_daily("morning_briefing", "Sabah Brifingi", briefing_ready, "info", speak=True, mood="mutlu")
            elif now.hour >= 21:
                emit_once_daily("evening_briefing", "Akşam Brifingi", briefing_ready, "info", speak=True, mood="normal")

        # 5. Canlı GS maç olayları (gol, kırmızı kart, devre, uzatma, bitiş)
        if live_match and live_match.get("id"):
            mid = str(live_match["id"])
            from profile_config import get_favorite_clubs as _gfc
            home = str(live_match.get("home", (_gfc() or ["Favori Takım"])[0]))
            away = str(live_match.get("away", "Rakip"))
            h_sc = int(live_match.get("home_score", 0))
            a_sc = int(live_match.get("away_score", 0))
            h_rc = int(live_match.get("home_red", 0))
            a_rc = int(live_match.get("away_red", 0))
            status = str(live_match.get("status", "")).upper()
            minute = str(live_match.get("minute", "")).strip()
            scorer = str(live_match.get("last_scorer", "")).strip()

            prev = self._last_match_snapshot.get(mid)
            score_txt = f"{home} {h_sc}-{a_sc} {away}"
            min_txt = f" ({minute})" if minute else ""

            status_labels = {
                "1H": ("Maç Başladı", f"{home} - {away} karşılaşması başladı.", "mutlu"),
                "HT": ("Devre Arası", f"İlk yarı sona erdi. Skor: {score_txt}", "normal"),
                "2H": ("İkinci Devre Başladı", f"İkinci yarı başladı. Skor: {score_txt}", "normal"),
                "ET": ("Uzatmalar", f"Maç uzatmalara gitti! Skor: {score_txt}", "uyarili"),
                "PEN": ("Penaltılar", f"Maç penaltılara kaldı! Skor: {score_txt}", "uyarili"),
                "FT": ("Maç Bitti", f"Maç sona erdi. Sonuç: {score_txt}", "normal"),
            }
            if status in status_labels and (prev is None or prev.get("status") != status):
                t, msg, mood = status_labels[status]
                emit_event_once(f"{mid}:status:{status}", t, msg, "info", speak=True, mood=mood)

            if prev is not None:
                if h_sc > prev.get("home_score", 0):
                    who = f" — {scorer}" if scorer else ""
                    emit_event_once(f"{mid}:goal:{h_sc}-{a_sc}", f"GOL! {home}", f"{home} gol attı{who}! Skor: {score_txt}{min_txt}", "ok", speak=True, mood="mutlu")
                if a_sc > prev.get("away_score", 0):
                    who = f" — {scorer}" if scorer else ""
                    emit_event_once(f"{mid}:goal:{h_sc}-{a_sc}", f"Gol: {away}", f"{away} gol attı{who}. Skor: {score_txt}{min_txt}", "warn", speak=True, mood="uyarili")
                if h_rc > prev.get("home_red", 0):
                    emit_event_once(f"{mid}:red_h:{h_rc}", f"Kırmızı Kart ({home})", f"{home} kırmızı kart gördü!{min_txt} Skor: {score_txt}", "warn", speak=True, mood="uyarili")
                if a_rc > prev.get("away_red", 0):
                    emit_event_once(f"{mid}:red_a:{a_rc}", f"Kırmızı Kart ({away})", f"{away} kırmızı kart gördü!{min_txt} Skor: {score_txt}", "ok", speak=True, mood="mutlu")

            self._last_match_snapshot[mid] = {
                "status": status, "home_score": h_sc, "away_score": a_sc,
                "home_red": h_rc, "away_red": a_rc,
            }

        # 6. F1 Seans & Yarış uyarıları
        if f1_session and f1_session.get("id"):
            fid = str(f1_session["id"])
            comp = str(f1_session.get("competition", "Formula 1"))
            stype = str(f1_session.get("type", "Seans"))
            fstat = str(f1_session.get("status", "")).upper()
            in_min = f1_session.get("starts_in_min")
            flag = str(f1_session.get("flag", "")).upper()
            prev_f1 = self._last_f1_snapshot.get(fid)

            if isinstance(in_min, int) and 0 < in_min <= 30:
                emit_event_once(f"f1:{fid}:soon", f"F1 Yaklaşıyor: {comp}", f"{stype} seansına {in_min} dakika kaldı.", "info", speak=True, mood="mutlu")
            if fstat in ("LIVE", "IN PROGRESS") and (prev_f1 is None or prev_f1.get("status") != fstat):
                emit_event_once(f"f1:{fid}:start", f"F1 Başladı: {comp}", f"{stype} başladı!", "ok", speak=True, mood="mutlu")
            if fstat in ("COMPLETED", "FINISHED") and (prev_f1 is None or prev_f1.get("status") != fstat):
                emit_event_once(f"f1:{fid}:end", f"F1 Bitti: {comp}", f"{stype} tamamlandı.", "info", speak=True, mood="normal")
            if flag in ("RED", "SAFETY_CAR") and (prev_f1 is None or prev_f1.get("flag") != flag):
                lbl = "Kırmızı Bayrak" if flag == "RED" else "Güvenlik Aracı"
                emit_event_once(f"f1:{fid}:flag:{flag}", f"F1 {lbl}", f"{comp} {stype} sırasında {lbl} çıktı!", "warn", speak=True, mood="uyarili")

            self._last_f1_snapshot[fid] = {"status": fstat, "flag": flag}

        return alerts
