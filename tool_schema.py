# -*- coding: utf-8 -*-
"""Standart Tool Şeması ve Otomatik Argüman Doğrulama (Bağımsız / Pydantic gerektirmez)."""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


@dataclass
class ToolSchema:
    name: str
    desc: str
    required: List[str] = field(default_factory=list)
    allowed_values: Dict[str, List[str]] = field(default_factory=dict)
    aliases: Dict[str, str] = field(default_factory=dict)


CORE_TOOL_SCHEMAS: Dict[str, ToolSchema] = {
    "hava_durumu": ToolSchema(
        name="hava_durumu",
        desc="Belirtilen şehrin hava durumunu getirir.",
        required=["sehir"],
        aliases={"city": "sehir", "konum": "sehir"},
    ),
    "spor_fikstur": ToolSchema(
        name="spor_fikstur",
        desc="Takım/F1 maç takvimi ve skor bilgisini ayrı araç olarak sorgular.",
        required=["konu"],
        aliases={"takim": "konu", "sorgu": "konu"},
    ),
    "gorev_islem": ToolSchema(
        name="gorev_islem",
        desc="Görev ekle, listele veya tamamla.",
        required=["islem"],
        allowed_values={"islem": ["ekle", "listele", "tamamla", "sil"]},
        aliases={"action": "islem", "komut": "islem"},
    ),
    "pc_kontrol": ToolSchema(
        name="pc_kontrol",
        desc="Sistem durumu veya uygulama aç/kapat işlemleri.",
        required=["islem"],
        allowed_values={"islem": ["durum", "ac", "kapat", "ping"]},
        aliases={"action": "islem", "komut": "islem"},
    ),
}


def validate_tool_args(tool_name: str, raw_args: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], str]:
    """Argümanları normalize eder ve şemaya göre doğrular. (ok, temiz_args, hata_ipucu) döndürür."""
    schema = CORE_TOOL_SCHEMAS.get(tool_name)
    args = dict(raw_args or {})
    if not schema:
        return True, args, ""

    # Alias normalizasyonu
    for old_key, new_key in schema.aliases.items():
        if old_key in args and new_key not in args:
            args[new_key] = args.pop(old_key)

    missing = [k for k in schema.required if not str(args.get(k, "")).strip()]
    if missing:
        hint = (
            f"Eksik argüman: {', '.join(missing)} | "
            f"Gerekli alanlar: {', '.join(schema.required)}"
        )
        return False, args, hint

    for key, allowed in schema.allowed_values.items():
        val = str(args.get(key, "")).strip().lower()
        if val not in allowed:
            hint = f"Geçersiz '{key}' değeri: '{val}' | Geçerli: {', '.join(allowed)}"
            return False, args, hint
        args[key] = val

    return True, args, ""


def run_tool_with_schema(tool_name: str, raw_args: Dict[str, Any], fn: Callable[..., Any]) -> Dict[str, Any]:
    """Aracı şema doğrulaması ve standart çıktı kontratıyla çalıştırır."""
    ok, clean_args, err = validate_tool_args(tool_name, raw_args)
    if not ok:
        return {"ok": False, "tool": tool_name, "error": err, "data": None}
    try:
        res = fn(**clean_args)
        return {"ok": True, "tool": tool_name, "error": "", "data": res}
    except Exception as e:
        return {"ok": False, "tool": tool_name, "error": f"{type(e).__name__}: {e}", "data": None}


def health_ping() -> Dict[str, Any]:
    """Standart read-only health/ping kontratı."""
    return {"ok": True, "schemas": sorted(CORE_TOOL_SCHEMAS.keys())}
