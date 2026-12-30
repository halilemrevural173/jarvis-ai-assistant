# -*- coding: utf-8 -*-
"""Yerel niyet yönlendirici köprüsü. (re-export: kök local_router.py)"""

import local_router as _root_mod
from local_router import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]