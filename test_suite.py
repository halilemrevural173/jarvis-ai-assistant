# -*- coding: utf-8 -*-
"""Jarvis / Robot Core otomatik doğrulama test paketi."""

import py_compile
import sys
from datetime import datetime

passed = 0
failed = 0


def check(name, fn):
    global passed, failed
    try:
        fn()
        print(f"[PASS] {name}")
        passed += 1
    except Exception as exc:
        print(f"[FAIL] {name} -> {exc}")
        failed += 1


for mod in ("settings.py", "security.py", "proactive_rules.py", "sports_live.py", "web_server.py", "services.py", "self_heal.py", "local_router.py", "esp32_protocol.py"):
    def _compile(m=mod):
        py_compile.compile(m, doraise=True)
    check(f"py_compile: {mod}", _compile)


def _test_proactive_gs():
    from proactive_rules import ProactiveRuleEngine
    eng = ProactiveRuleEngine()
    a1 = eng.evaluate(now=datetime(2026, 12, 27, 20, 0), live_match={
        "id": "m1", "home": "Galatasaray", "away": "Rakip",
        "home_score": 0, "away_score": 0, "home_red": 0, "away_red": 0, "status": "1H", "minute": "1'",
    })
    assert any("Başladı" in x["title"] for x in a1), f"1H eksik: {a1}"
    a2 = eng.evaluate(now=datetime(2026, 12, 27, 20, 15), live_match={
        "id": "m1", "home": "Galatasaray", "away": "Rakip",
        "home_score": 1, "away_score": 0, "home_red": 0, "away_red": 1, "status": "1H", "minute": "15'", "last_scorer": "Icardi",
    })
    titles = [x["title"] for x in a2]
    assert any("GOL" in t for t in titles), f"Gol eksik: {titles}"
    assert any("Kırmızı Kart" in t for t in titles), f"Kırmızı kart eksik: {titles}"
check("proactive_rules: GS canlı maç olayları", _test_proactive_gs)


def _test_proactive_f1():
    from proactive_rules import ProactiveRuleEngine
    eng = ProactiveRuleEngine()
    af = eng.evaluate(f1_session={
        "id": "f1_1", "competition": "Monza GP", "type": "Race", "status": "SCHEDULED", "starts_in_min": 20, "flag": ""
    })
    assert any("F1 Yaklaşıyor" in x["title"] for x in af), f"F1 eksik: {af}"
check("proactive_rules: F1 seans uyarısı", _test_proactive_f1)


def _test_self_heal():
    import self_heal
    self_heal.record_success("test_mod")
    assert not self_heal.is_tripped("test_mod")
    self_heal.record_error("test_mod", RuntimeError("e1"))
    self_heal.record_error("test_mod", RuntimeError("e2"))
    tripped = self_heal.record_error("test_mod", RuntimeError("e3"))
    assert tripped and self_heal.is_tripped("test_mod")
    rep = self_heal.get_health_report()
    assert any(x["module"] == "test_mod" for x in rep["tripped"])
    self_heal.record_success("test_mod")
check("self_heal: 3 hata -> circuit breaker", _test_self_heal)


def _test_local_router():
    from local_router import try_local_intent
    ans = try_local_intent("saat kaç")
    assert ans and "Saat" in ans, f"Beklenmeyen yanıt: {ans}"
check("local_router: saat kaç yerel yanıt", _test_local_router)


def _test_esp32():
    from esp32_protocol import build_state_packet, enqueue_command, pop_commands
    pkt = build_state_packet()
    assert pkt.get("type") == "state" and "mood" in pkt and "oled" in pkt
    enqueue_command("wave", speed=2)
    cmds = pop_commands()
    assert len(cmds) == 1 and cmds[0]["cmd"] == "wave"
check("esp32_protocol: durum paketi & komut kuyruğu", _test_esp32)

def _test_snapshot_mgr():
    import sqlite3, tempfile
    from pathlib import Path
    import snapshot_mgr
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        db = tdir / "robot_memory.db"
        conn = sqlite3.connect(str(db))
        conn.execute("CREATE TABLE t (v TEXT)")
        conn.execute("INSERT INTO t VALUES ('before')")
        conn.commit()
        conn.close()
        (tdir / "robot_settings.json").write_text('{"mode":"v1"}', encoding="utf-8")

        meta = snapshot_mgr.create_snapshot(label="test", reason="unit", base_dir=str(tdir), data_dir=str(tdir))
        assert "robot_memory.db" in meta["files"] and "robot_settings.json" in meta["files"]

        conn = sqlite3.connect(str(db))
        conn.execute("UPDATE t SET v = 'after'")
        conn.commit()
        conn.close()
        (tdir / "robot_settings.json").write_text('{"mode":"v2"}', encoding="utf-8")

        ok, msg = snapshot_mgr.rollback_snapshot(meta["id"], base_dir=str(tdir), data_dir=str(tdir))
        assert ok, msg
        conn = sqlite3.connect(str(db))
        val = conn.execute("SELECT v FROM t").fetchone()[0]
        conn.close()
        assert val == "before", f"Beklenen 'before', gelen {val!r}"
        assert '"v1"' in (tdir / "robot_settings.json").read_text(encoding="utf-8")
check("snapshot_mgr: oluşturma ve rollback", _test_snapshot_mgr)

print(f"\nSONUÇ: {passed} PASS, {failed} FAIL")
if __name__ == "__main__":
    sys.exit(0 if failed == 0 else 1)
