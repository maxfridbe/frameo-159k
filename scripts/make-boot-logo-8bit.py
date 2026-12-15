#!/usr/bin/env python3
"""Convert a 1920x1080 image into an exact 2,074,674-byte 8-bit 255-color BMP
for rk3326-863-lp3-v10 Rockchip RSCE logo.bmp / logo_kernel.bmp slots.

Usage:
    python3 make-boot-logo-8bit.py input.png output.bmp
"""
import os
import sys
from PIL import Image

EXPECTED_SIZE = 2074674  # 14 + 40 + 255*4 + 1920*1080


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(f"Usage: {sys.argv[0]} <input_image> <output_8bit.bmp>")
    src, dst = sys.argv[1], sys.argv[2]
    im = Image.open(src).convert("RGB")
    if im.size != (1920, 1080):
        im = im.resize((1920, 1080), Image.Resampling.LANCZOS)
    quantized = im.quantize(colors=255)
    quantized.save(dst, format="BMP")
    sz = os.path.getsize(dst)
    print(f"Wrote {dst}: {sz} bytes (exact slot match {EXPECTED_SIZE}: {sz == EXPECTED_SIZE})")
    if sz > EXPECTED_SIZE:
        sys.exit(f"ERROR: Output BMP ({sz} B) exceeds RSCE slot ({EXPECTED_SIZE} B)!")


if __name__ == "__main__":
    main()
