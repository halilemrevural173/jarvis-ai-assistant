# -*- coding: utf-8 -*-
"""Robot Core v35.10 — ReAct Loop: Öz-Eleştirili Çok Turlu Otonom Döngü (sıfır API)."""

import datetime
import json
import sqlite3
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "react_state.db"


def _tr_lower(text: str) -> str:
    return (text or "").replace("İ", "i").replace("I", "ı").lower()


def _emit_safe(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from event_bus import emit
        emit(topic, payload=payload, source="react_loop")
    except Exception:
        pass


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH), timeout=5.0)
    try:
        con.execute("PRAGMA journal_mode=WAL;")
    except sqlite3.Error:
        pass
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goal TEXT NOT NULL,
            status TEXT NOT NULL,
            iterations INTEGER NOT NULL,
            trace_json TEXT NOT NULL,
            ts TEXT NOT NULL
        )
        """
    )
    con.commit()
    return con


def _pick_tool(goal: str, tried: List[str]) -> Optional[Tuple[str, Callable[[], str]]]:
    g = _tr_lower(goal or "")
    candidates: List[Tuple[str, Callable[[], str]]] = []

    if any(k in g for k in ("hata", "kod", "sözdizimi", "sozdizimi", "bom", "kontrol", "proje")):
        candidates.append(("self_coder_scan", lambda: __import__("self_coder").scan_all_python()))
        candidates.append(("workspace_graph", lambda: __import__("workspace_graph").format_workspace_report()))

    if any(k in g for k in ("durum", "sistem", "odak", "pil", "ram", "analiz")):
        candidates.append(("cortex_report", lambda: __import__("cortex_engine").format_cortex_report()))

    if any(k in g for k in ("hafıza", "hafiza", "bellek", "kural")):
        candidates.append(("mem_os_status", lambda: __import__("mem_os").format_memos_status()))

    # Her zaman yedek olarak kullanılabilecek güvenli araçlar
    candidates.append(("cortex_report", lambda: __import__("cortex_engine").format_cortex_report()))
    candidates.append(("self_coder_scan", lambda: __import__("self_coder").scan_all_python()))

    for name, fn in candidates:
        if name not in tried:
            return name, fn
    return None


def _reflect(output: str) -> Tuple[bool, str]:
    txt = (output or "").strip()
    if not txt:
        return False, "Çıktı boş geldi; farklı araç denenmeli."
    low = _tr_lower(txt)
    if "traceback" in low or "[hata]" in low:
        return False, "Çıktıda hata tespit edildi; alternatif stratejiye geçiliyor."
    if len(txt) < 15:
        return False, "Çıktı çok kısa/yetersiz."
    return True, "Çıktı yeterli ve hatasız; hedef karşılandı."


def run_react(goal: str, max_iters: int = 3) -> str:
    clean = (goal or "").strip()[:400]
    if not clean:
        return "ReAct için bir hedef belirtmelisin (örnek: 'react: proje kodlarını ve sistem durumunu kontrol et')."

    try:
        eff_max = max(1, min(8, int(max_iters)))
    except (TypeError, ValueError):
        eff_max = 3

    _emit_safe("react.started", {"goal": clean})
    tried: List[str] = []
    trace: List[Dict[str, Any]] = []
    final_status = "tamamlanamadi"
    need_multi = " ve " in _tr_lower(clean)

    for i in range(1, eff_max + 1):
        picked = _pick_tool(clean, tried)
        if picked is None:
            break
        tool_name, fn = picked
        tried.append(tool_name)

        try:
            obs = str(fn())
        except Exception as exc:
            obs = f"[HATA] {tool_name}: {exc}"

        ok, critique = _reflect(obs)
        short_obs = obs.replace("\n", " | ")[:140]
        trace.append({
            "iter": i,
            "action": tool_name,
            "ok": ok,
            "critique": critique,
            "observation": short_obs,
        })
        _emit_safe("react.step", {"iter": i, "action": tool_name, "ok": ok})

        if ok and i >= (2 if need_multi else 1):
            final_status = "basarili"
            break

    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        con = _conn()
        try:
            con.execute(
                "INSERT INTO runs (goal, status, iterations, trace_json, ts) VALUES (?, ?, ?, ?, ?)",
                (clean, final_status, len(trace), json.dumps(trace, ensure_ascii=False), ts),
            )
            con.commit()
        finally:
            con.close()
    except sqlite3.Error:
        pass

    _emit_safe("react.finished", {"goal": clean, "status": final_status, "iters": len(trace)})

    lines = [
        f"ReAct Öz-Eleştirili Döngü -> '{clean}' ({final_status}, {len(trace)} tur):",
    ]
    for step in trace:
        tag = "OK" if step["ok"] else "TEKRAR"
        lines.append(f" Tur {step['iter']} [{tag}] Eylem={step['action']} -> {step['critique']}")
        lines.append(f" Gözlem: {step['observation']}")
    return "\n".join(lines)


def format_react_status() -> str:
    try:
        con = _conn()
        try:
            total = con.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
            ok_cnt = con.execute("SELECT COUNT(*) FROM runs WHERE status = 'basarili'").fetchone()[0]
            recent = con.execute(
                "SELECT goal, status, iterations, ts FROM runs ORDER BY id DESC LIMIT 4"
            ).fetchall()
        finally:
            con.close()
    except sqlite3.Error as exc:
        return f"ReAct Döngüsü (State Graph) okunamadı: {exc}"

    lines = [
        "ReAct Döngüsü (State Graph) Durumu:",
        f"- Toplam oturum: {total} | Başarılı: {ok_cnt}",
    ]
    if recent:
        lines.append("- Son oturumlar:")
        for g, st, it, ts in recent:
            lines.append(f" * [{ts}] ({st}, {it} tur) {g[:60]}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(run_react("proje kodlarını ve sistem durumunu analiz et"))
    print(format_react_status())