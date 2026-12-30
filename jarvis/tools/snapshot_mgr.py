# -*- coding: utf-8 -*-
"""Anlık görüntü/yedek yöneticisi köprüsü. (re-export: kök snapshot_mgr.py)"""

import snapshot_mgr as _root_mod
from snapshot_mgr import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]