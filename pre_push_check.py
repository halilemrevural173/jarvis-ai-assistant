# -*- coding: utf-8 -*-
"""GitHub arındırma ve push öncesi tek komutluk kontrol betiği (v35.10)."""

import json
import py_compile
import re
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def check_bom_and_compile() -> list[str]:
    errors: list[str] = []
    for p in sorted(BASE_DIR.glob("*.py")):
        if p.name.startswith("_"):
            continue
        raw = p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM bulundu: {p.name}")
        try:
            py_compile.compile(str(p), doraise=True)
        except Exception as exc:
            errors.append(f"Derleme hatası ({p.name}): {exc}")
    return errors


def check_secrets() -> list[str]:
    import secret_scanner

    report = secret_scanner.scan_secrets()
    if "bulunmadı" in report:
        print(f"[OK] {report}")
        return []
    return [report]


def check_unittests() -> list[str]:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for name in ("test_asama2", "test_asama3_rag", "test_asama4"):
        suite.addTests(loader.loadTestsFromName(name))
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    if res.wasSuccessful():
        return []
    return [f"Unittest başarısız: {len(res.failures)} fail, {len(res.errors)} error"]


def check_regressions() -> list[str]:
    import code_runner
    import local_router
    import policy_guard
    import security
    import tool_schema

    cfg = json.loads((BASE_DIR / "regression_cases.json").read_text(encoding="utf-8"))
    errors: list[str] = []

    for case in cfg["policy_guard"]:
        got = policy_guard.classify_action(case["action"])["level"]
        if got != case["expected_level"]:
            errors.append(f"policy_guard[{case['action']}]: beklenen={case['expected_level']}, gelen={got}")

    for case in cfg["tool_schema"]:
        ok, clean, err = tool_schema.validate_tool_args(case["tool"], case["args"])
        if ok != case["expect_ok"]:
            errors.append(f"tool_schema[{case['tool']}]: ok={ok}, err={err}")
        elif case["expect_ok"] and clean.get(case["expect_key"]) != case["expect_val"]:
            errors.append(f"tool_schema[{case['tool']}]: {case['expect_key']}={clean.get(case['expect_key'])}")
        elif not case["expect_ok"] and case["error_contains"] not in (err or ""):
            errors.append(f"tool_schema[{case['tool']}]: beklenen hata '{case['error_contains']}' yok ({err})")

    cr = cfg["code_runner"]
    safe_ok, issues = code_runner.audit_code_ast(cr["blocked_snippet"])
    if safe_ok or not issues:
        errors.append("code_runner: tehlikeli AST engellenmedi")
    out = code_runner.run_safe_python(cr["safe_snippet"])
    if cr["expect_contains"] not in out:
        errors.append(f"code_runner: beklenen çıktı '{cr['expect_contains']}' yok ({out})")

    for case in cfg["local_router"]:
        res = local_router.try_local_intent(case["input"])
        if case.get("expect_none"):
            if res is not None:
                errors.append(f"local_router[empty]: None beklendi, gelen={res!r}")
        elif not res or case["expect_contains"] not in res:
            errors.append(f"local_router[{case['input']}]: beklenen '{case['expect_contains']}', gelen={res!r}")

    sb = cfg["spor_word_boundary"]
    rx = re.compile(sb["pattern"])
    for s in sb["must_match"]:
        if not rx.search(s):
            errors.append(f"spor_word_boundary must_match başarısız: {s!r}")
    for s in sb["must_not_match"]:
        if rx.search(s):
            errors.append(f"spor_word_boundary must_not_match yanlış eşleşti: {s!r}")

    for case in cfg["security_mask"]:
        masked = security.mask_sensitive_text(case["input"])
        if case["expect_contains"] not in masked:
            errors.append(f"security_mask: beklenen '{case['expect_contains']}' yok ({masked!r})")

    return errors


def main() -> int:
    print("=== Jarvis Pre-Push Check (v35.10) ===")
    all_errors: list[str] = []

    steps = [
        ("BOM & py_compile", check_bom_and_compile),
        ("Secret Scanner", check_secrets),
        ("Unittests", check_unittests),
        ("Regression Cases", check_regressions),
    ]
    for label, fn in steps:
        errs = fn()
        if errs:
            print(f"[FAIL] {label}:")
            for e in errs:
                print(f"  - {e}")
            all_errors.extend(errs)
        else:
            print(f"[PASS] {label}")

    if all_errors:
        print(f"\nSONUC: {len(all_errors)} sorun bulundu. Push oncesi duzelt.")
        return 1
    print("\nSONUC: TUM KONTROLLER GECTI. Repo temiz.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())