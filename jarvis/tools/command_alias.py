# -*- coding: utf-8 -*-
"""Komut takma ad ve makro köprüsü. (re-export: kök command_alias.py)"""

import command_alias as _root_mod
from command_alias import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]