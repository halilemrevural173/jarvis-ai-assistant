# -*- coding: utf-8 -*-
"""jarvis/ paket iskeleti, döngüsel importsuzluk ve scripts/ wrapper testleri."""

import ast
from collections import defaultdict
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent


class TestJarvisArchitecture(unittest.TestCase):
    def test_jarvis_subpackages_importable(self):
        import jarvis
        import jarvis.core as jc
        import jarvis.hardware as jh
        import jarvis.memory as jm
        import jarvis.tools as jt
        import jarvis.ui as ju

        for pkg in (jc, jm, jt, ju, jh):
            self.assertTrue(hasattr(pkg, "__all__"))
            self.assertGreater(len(pkg.__all__), 0)

        self.assertEqual(
            set(jarvis.__all__),
            {"core", "memory", "tools", "ui", "hardware"},
        )

    def test_reexport_identity_for_core(self):
        import event_bus as root_eb
        import intent_bus as root_ib
        import local_router as root_lr
        import policy_guard as root_pg
        from jarvis.core import event_bus, intent_bus, local_router, policy_guard

        self.assertIs(intent_bus.dispatch_intent, root_ib.dispatch_intent)
        self.assertIs(local_router.try_local_intent, root_lr.try_local_intent)
        self.assertIs(policy_guard.classify_action, root_pg.classify_action)
        self.assertEqual(event_bus.__file__ is not None, root_eb.__file__ is not None)

    def test_zero_circular_imports_in_root(self):
        py_files = sorted(p for p in ROOT.glob("*.py") if not p.name.startswith("_"))
        mods = {p.stem for p in py_files}
        outgoing = defaultdict(set)

        for p in py_files:
            tree = ast.parse(p.read_text(encoding="utf-8-sig"), filename=p.name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0]
                        if root in mods and root != p.stem:
                            outgoing[p.stem].add(root)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    root = node.module.split(".")[0]
                    if root in mods and root != p.stem:
                        outgoing[p.stem].add(root)

        cycles = sorted(
            {
                tuple(sorted((a, b)))
                for a, targets in outgoing.items()
                for b in targets
                if a in outgoing.get(b, set())
            }
        )
        self.assertEqual(cycles, [], f"Döngüsel import tespit edildi: {cycles}")

    def test_scripts_wrappers_valid_and_no_bom(self):
        scripts_dir = ROOT / "scripts"
        if not scripts_dir.exists():
            self.skipTest("scripts/ klasörü henüz oluşturulmamış")
        wrappers = sorted(scripts_dir.glob("*.py"))
        self.assertGreater(len(wrappers), 0)
        for w in wrappers:
            raw = w.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM bulundu: {w}")
            self.assertTrue((ROOT / w.name).exists(), f"Kök hedef eksik: {w.name}")


if __name__ == "__main__":
    unittest.main()