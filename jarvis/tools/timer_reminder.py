# -*- coding: utf-8 -*-
"""Zamanlayıcı ve hatırlatıcı köprüsü. (re-export: kök timer_reminder.py)"""

import timer_reminder as _root_mod
from timer_reminder import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]