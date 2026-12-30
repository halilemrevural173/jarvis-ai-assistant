# -*- coding: utf-8 -*-
"""Eklenti yöneticisi köprüsü. (re-export: kök plugins_mgr.py)"""

import plugins_mgr as _root_mod
from plugins_mgr import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]