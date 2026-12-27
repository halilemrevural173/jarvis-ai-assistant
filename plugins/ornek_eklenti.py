# -*- coding: utf-8 -*-
"""Örnek Jarvis eklentisi — plugins/ klasörüne yeni .py dosyaları ekleyerek genişletebilirsin."""

PLUGIN_NAME = "ornek_eklenti"
PLUGIN_DESC = "Örnek /selam_eklenti komutunu ve basit bir AI aracını sağlar."


def register(ctx):
    def _selam_cmd(arg: str) -> str:
        hedef = arg.strip() or "dostum"
        return f"Eklentiden selam {hedef}! (plugins/ornek_eklenti.py)"

    ctx.register_command("selam_eklenti", _selam_cmd)
