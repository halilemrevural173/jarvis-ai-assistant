# -*- coding: utf-8 -*-
"""Ses giriş/çıkış (TTS/STT) köprüsü. (re-export: kök audio.py)"""

import audio as _root_mod
from audio import *  # noqa: F401,F403

__all__ = [k for k in dir(_root_mod) if not k.startswith("__")]