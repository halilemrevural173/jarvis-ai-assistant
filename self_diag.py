# -*- coding: utf-8 -*-
import ast
import importlib
import inspect
import json
import os
import pathlib
import re
import sys
import tempfile
import traceback
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CORE_MODULES = [
    "settings", "security", "memory", "rag", "ai_router", "audio",
    "plugins_mgr", "body_bridge", "live_mgr", "services",
    "commands", "oled_worker", "web_server", "desktop_ui",
]


def add_result(results, category, name, status, detail="", tb=""):
    results.append({
        "category": category,
        "name": name,
        "status": status,  # OK | WARN | FAIL
        "detail": str(detail),
        "traceback": tb.strip(),
    })


def check_syntax(results):
    for p in sorted(ROOT.glob("*.py")):
        if p.name == pathlib.Path(__file__).name:
            continue
        try:
            src = p.read_text(encoding="utf-8-sig")
            ast.parse(src, filename=p.name)
            add_result(results, "Sozdizimi", p.name, "OK", "AST gecerli")
        except SyntaxError as e:
            add_result(results, "Sozdizimi", p.name, "FAIL", f"Satir {e.lineno}: {e.msg}")
        except Exception as e:
            add_result(results, "Sozdizimi", p.name, "FAIL", f"{type(e).__name__}: {e}")


def check_imports(results):
    loaded = {}
    for mod in CORE_MODULES:
        if not (ROOT / f"{mod}.py").exists():
            add_result(results, "Modul", f"{mod}.py", "WARN", "Dosya bulunamadi")
            continue
        try:
            loaded[mod] = importlib.import_module(mod)
            add_result(results, "Modul", f"{mod}.py", "OK", "Import basarili")
        except Exception as e:
            add_result(
                results, "Modul", f"{mod}.py", "FAIL",
                f"{type(e).__name__}: {e}",
                traceback.format_exc(limit=4),
            )
    return loaded


def check_config_funcs(loaded, results):
    cfg = loaded.get("settings")
    if not cfg:
        return
    for fn_name in ("get_state", "set_state", "tr_lower", "get_editable_settings"):
        if not hasattr(cfg, fn_name):
            add_result(results, "Fonksiyon", f"settings.{fn_name}", "FAIL", "Fonksiyon eksik")
            continue
        try:
            fn = getattr(cfg, fn_name)
            if fn_name == "tr_lower":
                out = fn("ISTANBUL")
                ok = out in ("istanbul", "\u0131stanbul")
                add_result(results, "Fonksiyon", "settings.tr_lower", "OK" if ok else "WARN", f"Cikti: {out}")
            elif fn_name == "get_editable_settings":
                d = fn()
                add_result(results, "Fonksiyon", "settings.get_editable_settings", "OK" if isinstance(d, dict) else "FAIL", f"{len(d) if isinstance(d, dict) else 0} ayar")
            elif fn_name == "get_state":
                _ = fn("active_model")
                add_result(results, "Fonksiyon", "settings.get_state", "OK", "Cagrilabilir")
            else:
                add_result(results, "Fonksiyon", f"settings.{fn_name}", "OK", "Mevcut")
        except Exception as e:
            add_result(results, "Fonksiyon", f"settings.{fn_name}", "FAIL", f"{type(e).__name__}: {e}", traceback.format_exc(limit=4))


def check_memory_funcs(loaded, results):
    mem_mod = loaded.get("memory")
    if not mem_mod or not hasattr(mem_mod, "MemoryManager"):
        return
    tmp_dir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmp_dir.name, "diag_test.db")
    mm = None
    try:
        mm = mem_mod.MemoryManager(db_path=db_path)
        s1 = mm.create_session("Diag-1")
        mm.add_message("user", "Merhaba test")
        s2 = mm.create_session("Diag-2")
        sw_ok = mm.switch_session(s1)
        sessions = mm.list_sessions(limit=10)
        mm.add_task("Diag gorev")
        tasks = mm.get_tasks()
        stats = mm.db_stats_summary()

        add_result(results, "Fonksiyon", "memory.sessions", "OK" if (sw_ok and len(sessions) >= 2 and s2 != s1) else "FAIL", f"switch={sw_ok}, sayi={len(sessions)}")
        add_result(results, "Fonksiyon", "memory.tasks", "OK" if len(tasks) >= 1 else "FAIL", f"gorev={len(tasks)}")
        add_result(results, "Fonksiyon", "memory.db_stats_summary", "OK" if stats else "WARN", str(stats)[:90])
    except Exception as e:
        add_result(results, "Fonksiyon", "memory.MemoryManager", "FAIL", f"{type(e).__name__}: {e}", traceback.format_exc(limit=4))
    finally:
        if mm:
            try:
                mm.close()
            except Exception:
                pass
        try:
            tmp_dir.cleanup()
        except Exception:
            pass


def check_router_and_services(loaded, results):
    router = loaded.get("ai_router")
    if router and hasattr(router, "ai_router"):
        obj = router.ai_router
        if hasattr(obj, "try_local_intent"):
            try:
                _ = obj.try_local_intent("durum")
                add_result(results, "Fonksiyon", "ai_router.try_local_intent", "OK", "Yerel niyet testi gecti")
            except Exception as e:
                add_result(results, "Fonksiyon", "ai_router.try_local_intent", "FAIL", f"{type(e).__name__}: {e}", traceback.format_exc(limit=4))

    svc = loaded.get("services")
    if svc and hasattr(svc, "build_unified_tools"):
        sig = inspect.signature(svc.build_unified_tools)
        add_result(results, "Fonksiyon", "services.build_unified_tools", "OK", f"Parametreler: {list(sig.parameters.keys())}")
    elif svc:
        add_result(results, "Fonksiyon", "services.build_unified_tools", "WARN", "Fonksiyon bulunamadi")


def check_web_assets(results):
    web_dir = ROOT / "web"
    for name in ("mobile.html", "desktop.html", "command.html", "i18n_ui.js"):
        p = web_dir / name
        if not p.exists():
            add_result(results, "Web", f"web/{name}", "WARN", "Dosya yok")
            continue
        try:
            txt = p.read_text(encoding="utf-8-sig")
            if name.endswith(".html"):
                trapped = re.search(r'<script\s+src="[^"]+"[^>]*>\s*[^<\s]', txt, re.IGNORECASE)
                if trapped:
                    add_result(results, "Web", f"web/{name}", "FAIL", "script src etiketi icinde sikismis inline JS var")
                else:
                    add_result(results, "Web", f"web/{name}", "OK", f"{len(txt)} karakter")
            else:
                add_result(results, "Web", f"web/{name}", "OK", f"{len(txt)} karakter")
        except Exception as e:
            add_result(results, "Web", f"web/{name}", "FAIL", f"{type(e).__name__}: {e}")


def run_diagnostics(write_report=True):
    results = []
    check_syntax(results)
    loaded = check_imports(results)
    check_config_funcs(loaded, results)
    check_memory_funcs(loaded, results)
    check_router_and_services(loaded, results)
    check_web_assets(results)

    counts = {"OK": 0, "WARN": 0, "FAIL": 0}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_path = None
    if write_report:
        report_dir = ROOT / "hata_raporlari"
        report_dir.mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = report_dir / f"hata_raporu_{ts}.md"
        json_path = report_dir / f"hata_raporu_{ts}.json"
        latest_err_path = report_dir / "son_hatalar.txt"

        lines = [
            f"# Fonksiyon Kontrol ve Hata Raporu ({now_s})",
            "",
            f"- **OK:** {counts['OK']}",
            f"- **UYARI:** {counts['WARN']}",
            f"- **HATA:** {counts['FAIL']}",
            "",
            "| Kategori | Oge | Durum | Detay |",
            "|---|---|---|---|",
        ]
        for r in results:
            det = r["detail"].replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['category']} | `{r['name']}` | **{r['status']}** | {det} |")
        fails = [r for r in results if r["status"] == "FAIL" and r["traceback"]]
        if fails:
            lines.extend(["", "## Hata Izleri (Traceback)"])
            for r in fails:
                lines.extend([f"### `{r['name']}`", "```text", r["traceback"], "```"])
        report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        payload = {
            "timestamp": now_s,
            "counts": counts,
            "results": results,
            "report_path": str(report_path),
            "json_path": str(json_path),
        }
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        issues = [r for r in results if r["status"] != "OK"]
        if issues:
            err_lines = [f"Hata/Uyari Ozeti ({now_s}) - WARN: {counts['WARN']}, FAIL: {counts['FAIL']}", ""]
            for r in issues:
                err_lines.append(f"[{r['status']}] {r['category']} -> {r['name']}: {r['detail']}")
                if r["traceback"]:
                    err_lines.append(r["traceback"])
                    err_lines.append("")
        else:
            err_lines = [f"({now_s}) Hata veya uyari bulunamadi. Tum kontroller temiz."]
        latest_err_path.write_text("\n".join(err_lines) + "\n", encoding="utf-8")

        return payload

    return {"timestamp": now_s, "counts": counts, "results": results, "report_path": None, "json_path": None}


def format_report_text(data):
    c = data["counts"]
    lines = [f"=== FONKSIYON KONTROL ({data['timestamp']}) ==="]
    lines.append(f"OK: {c['OK']} | UYARI: {c['WARN']} | HATA: {c['FAIL']}")
    for r in data["results"]:
        if r["status"] != "OK":
            lines.append(f"[{r['status']}] {r['category']} -> {r['name']}: {r['detail']}")
    if c["FAIL"] == 0 and c["WARN"] == 0:
        lines.append("Tum kontroller temiz gecti.")
    if data.get("report_path"):
        lines.append(f"Rapor kaydedildi: {data['report_path']}")
    return "\n".join(lines)


if __name__ == "__main__":
    data = run_diagnostics(write_report=True)
    if "--json" in sys.argv:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(format_report_text(data))
    sys.exit(1 if data["counts"]["FAIL"] > 0 else 0)