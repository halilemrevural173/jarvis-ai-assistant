# -*- coding: utf-8 -*-
"""Merkezi ayarlar köprüsü. (re-export: kök settings.py)"""

import settings as _root_mod
from settings import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]