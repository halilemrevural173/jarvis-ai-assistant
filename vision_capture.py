# -*- coding: utf-8 -*-
"""Ekran görüntüsü yakalama ve Vision API için küçültme/hazırlama modülü."""

import io
from pathlib import Path
from typing import Optional, Tuple

try:
    from PIL import ImageGrab, Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def capture_screen_jpeg(max_width: int = 1280, quality: int = 80, save_path: Optional[str] = None) -> Tuple[bool, bytes, str]:
    """Ekran görüntüsü alır, maksimum genişliğe küçültür ve JPEG baytları döndürür."""
    if not HAS_PIL:
        return False, b"", "Pillow (PIL) kurulu değil."
    try:
        img = ImageGrab.grab()
        if img.width > max_width:
            ratio = max_width / float(img.width)
            new_h = int(img.height * ratio)
            img = img.resize((max_width, new_h), Image.Resampling.LANCZOS)
        if img.mode != "RGB":
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        raw = buf.getvalue()
        if save_path:
            Path(save_path).write_bytes(raw)
        return True, raw, f"Yakalandı ({img.width}x{img.height}, {len(raw) // 1024} KB)"
    except Exception as e:
        return False, b"", f"Ekran yakalanamadı: {e}"
