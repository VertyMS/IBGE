#!/usr/bin/env python3
"""Prepare the HARP emblem for high-density displays during Pages deployment."""
from pathlib import Path
from math import ceil
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "assets" / "harpe-logo.webp"
TARGET_EDGE = 2460

with Image.open(LOGO) as source:
    image = source.convert("RGBA")
    width, height = image.size
    scale = max(1, ceil(TARGET_EDGE / max(width, height)))
    if scale > 1:
        image = image.resize((width * scale, height * scale), Image.Resampling.LANCZOS)
        image = image.filter(ImageFilter.UnsharpMask(radius=1.15, percent=105, threshold=3))
    temp = LOGO.with_name("harpe-logo-hd.webp")
    image.save(temp, "WEBP", quality=96, method=6, exact=True)
    temp.replace(LOGO)
    print(f"HARP emblem prepared: {width}x{height} -> {image.width}x{image.height}")
