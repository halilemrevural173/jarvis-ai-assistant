# -*- coding: utf-8 -*-
"""Yerel proje/veri yedekleme aracı. (wrapper: kök yedek_al.py)"""

from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    runpy.run_path(str(ROOT / "yedek_al.py"), run_name="__main__")