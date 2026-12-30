# -*- coding: utf-8 -*-
"""Anlamsal bellek köprüsü. (re-export: kök semantic_memory.py)"""

import semantic_memory as _root_mod
from semantic_memory import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]