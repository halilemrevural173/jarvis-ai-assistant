# -*- coding: utf-8 -*-
"""Robot Core v35.8 — Merkezi Yetki, Onay & Güvenlik Duvarı (Seviye 1/2/3 + JSONL Audit Log, sıfır API)."""

import datetime
import json
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
AUDIT_LOG = DATA_DIR / "audit.log"

LEVEL_1_READ = {
    "status", "durum", "telemetri", "rapor", "ara", "search", "oku", "read", "list", "liste",
}
LEVEL_2_REVERSIBLE = {
    "focus", "odak", "timer", "sayac", "sayaç", "note", "not", "rag", "indeks", "move_cursor",
}
LEVEL_3_CRITICAL = {
    "shutdown", "kapat", "restart", "yeniden baslat", "delete", "sil", "empty_recycle_bin",
    "cop", "çöp", "click", "tikla", "tıkla", "press_vk", "patch", "yama", "write_file", "format",
}


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="policy_guard")
    except Exception:
        pass


def classify_action(action: str) -> Dict[str, Any]:
    """Aksiyon metnini risk seviyesine (1/2/3) göre sınıflandırır."""
    low = (action or "").strip().lower()
    level = 1
    label = "Seviye 1 — Salt Okuma / Güvenli"
    needs_confirm = False

    if any(k in low for k in LEVEL_3_CRITICAL):
        level = 3
        label = "Seviye 3 — Kritik / Onay Gerekli"
        needs_confirm = True
    elif any(k in low for k in LEVEL_2_REVERSIBLE):
        level = 2
        label = "Seviye 2 — Geri Alınabilir"
        needs_confirm = False

    return {
        "action": action,
        "level": level,
        "label": label,
        "needs_confirm": needs_confirm,
        "allowed": not needs_confirm,
    }


def log_audit(action: str, decision: Dict[str, Any], source: str = "router") -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": source,
        "action": action,
        "level": decision.get("level", 1),
        "needs_confirm": decision.get("needs_confirm", False),
    }
    try:
        with AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def check_permission(action: str, source: str = "router") -> Dict[str, Any]:
    dec = classify_action(action)
    log_audit(action, dec, source=source)
    _emit_safe("policy.checked", {"action": action[:40], "level": dec["level"], "needs_confirm": dec["needs_confirm"]})
    return dec


def get_recent_audits(limit: int = 5) -> List[Dict[str, Any]]:
    if not AUDIT_LOG.is_file():
        return []
    try:
        lines = [ln.strip() for ln in AUDIT_LOG.read_text(encoding="utf-8").splitlines() if ln.strip()]
        out: List[Dict[str, Any]] = []
        for ln in lines[-max(1, limit):]:
            try:
                out.append(json.loads(ln))
            except Exception:
                continue
        return out
    except Exception:
        return []


def format_policy_status() -> str:
    recent = get_recent_audits(limit=5)
    total = 0
    if AUDIT_LOG.is_file():
        try:
            total = sum(1 for ln in AUDIT_LOG.read_text(encoding="utf-8").splitlines() if ln.strip())
        except Exception:
            total = 0
    lines = [
        "Güvenlik Duvarı (Policy Guard) Durumu:",
        f"- Toplam denetim kaydı (audit.log): {total}",
        "- Politikalar: Seviye 1 (Oto), Seviye 2 (Oto + Kayıt), Seviye 3 (Onay Gerekli)",
    ]
    if recent:
        lines.append("- Son denetimler:")
        for r in recent:
            lines.append(f"  * [{r.get('ts', '?')}] S{r.get('level', '?')} | {r.get('action', '')}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(check_permission("sistem durumunu oku", source="self_test"))
    print(check_permission("empty_recycle_bin", source="self_test"))
    print(format_policy_status())