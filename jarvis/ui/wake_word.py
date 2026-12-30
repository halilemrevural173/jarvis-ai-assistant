# -*- coding: utf-8 -*-
"""Uyandırma kelimesi köprüsü. (re-export: kök wake_word.py)"""

import wake_word as _root_mod
from wake_word import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]