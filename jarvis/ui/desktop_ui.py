# -*- coding: utf-8 -*-
"""Tkinter masaüstü arayüzü köprüsü. (re-export: kök desktop_ui.py)"""

import desktop_ui as _root_mod
from desktop_ui import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]