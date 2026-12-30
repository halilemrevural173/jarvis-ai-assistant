# -*- coding: utf-8 -*-
"""WebView2 masaüstü arayüzü köprüsü. (re-export: kök desktop_ui_web.py)"""

import desktop_ui_web as _root_mod
from desktop_ui_web import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]