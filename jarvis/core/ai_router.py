# -*- coding: utf-8 -*-
"""Bulut/yerel LLM yönlendirici köprüsü. (re-export: kök ai_router.py)"""

import ai_router as _root_mod
from ai_router import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]