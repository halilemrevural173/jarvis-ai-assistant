# -*- coding: utf-8 -*-
"""Ana servisler (spor, hava, yedekleme vb.) köprüsü. (re-export: kök services.py)"""

import services as _root_mod
from services import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]