# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Salt okunur Gmail ve Google Takvim sabah brifingi bağlayıcısı."""

import datetime
import os
from pathlib import Path
from typing import Dict, List

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
]

BASE_DIR = Path(__file__).resolve().parent
CREDS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"


def _get_google_creds():
    """OAuth token.json veya credentials.json üzerinden yetki döndürür; yoksa None."""
    if not CREDS_FILE.is_file() and not TOKEN_FILE.is_file():
        return None
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        return None

    creds = None
    if TOKEN_FILE.is_file():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        elif CREDS_FILE.is_file():
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        else:
            return None
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return creds


def get_today_calendar_events(max_results: int = 5) -> List[str]:
    """Bugünkü Google Takvim etkinliklerini listeler."""
    creds = _get_google_creds()
    if not creds:
        return []
    try:
        from googleapiclient.discovery import build
        service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        now = datetime.datetime.now(datetime.timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        end = now.replace(hour=23, minute=59, second=59, microsecond=0).isoformat()
        events_result = service.events().list(
            calendarId="primary",
            timeMin=start,
            timeMax=end,
            maxResults=max_results,
            singleEvents=True,
            orderBy="startTime",
        ).execute()
        lines: List[str] = []
        for ev in events_result.get("items", []):
            summary = ev.get("summary", "Adsız etkinlik")
            st = ev.get("start", {}).get("dateTime") or ev.get("start", {}).get("date", "")
            hm = st[11:16] if "T" in st else "Tüm gün"
            lines.append(f"{hm} - {summary}")
        return lines
    except Exception:
        return []


def get_unread_emails(max_results: int = 3) -> List[str]:
    """Okunmamış son önemli Gmail başlıklarını döndürür."""
    creds = _get_google_creds()
    if not creds:
        return []
    try:
        from googleapiclient.discovery import build
        service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        res = service.users().messages().list(
            userId="me",
            q="is:unread in:inbox",
            maxResults=max_results,
        ).execute()
        lines: List[str] = []
        for item in res.get("messages", []):
            msg = service.users().messages().get(
                userId="me",
                id=item["id"],
                format="metadata",
                metadataHeaders=["From", "Subject"],
            ).execute()
            headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
            subj = headers.get("Subject", "(Konu yok)").strip()
            sender = headers.get("From", "").split("<")[0].strip().strip('"')
            lines.append(f"{sender}: {subj}" if sender else subj)
        return lines
    except Exception:
        return []


def build_google_briefing_section() -> str:
    """Mevcut sabah/günlük brifinge eklenecek kısa Google özet metni."""
    if not CREDS_FILE.is_file() and not TOKEN_FILE.is_file():
        return ""
    parts: List[str] = []
    events = get_today_calendar_events()
    if events:
        parts.append("Takvim:\n" + "\n".join(f"- {e}" for e in events))
    mails = get_unread_emails()
    if mails:
        parts.append("Okunmamış Mailler:\n" + "\n".join(f"- {m}" for m in mails))
    return "\n\n".join(parts)


if __name__ == "__main__":
    sec = build_google_briefing_section()
    if sec:
        print(sec)
    else:
        print("[BILGI] credentials.json / token.json henuz yok; yerel brifing sorunsuz devam eder.")
