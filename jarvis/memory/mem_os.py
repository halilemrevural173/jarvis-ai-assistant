# -*- coding: utf-8 -*-
"""Bellek işletim katmanı köprüsü. (re-export: kök mem_os.py)"""

import mem_os as _root_mod
from mem_os import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]