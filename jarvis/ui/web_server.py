# -*- coding: utf-8 -*-
"""Yerel web paneli ve API sunucusu köprüsü. (re-export: kök web_server.py)"""

import web_server as _root_mod
from web_server import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]