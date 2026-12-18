#!/usr/bin/env python3
# Copyright (c) 2026 The Newcoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Generate the Newcoin app icon (green coin with a white N) as PNG and ICO."""
import pathlib

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
ICONS = ROOT / "src" / "qt" / "res" / "icons"
SIZE = 1024


def draw_icon():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((32, 32, SIZE - 32, SIZE - 32), fill=(22, 128, 82, 255))
    d.ellipse((96, 96, SIZE - 96, SIZE - 96), outline=(255, 255, 255, 255), width=28)
    # Block letter N from two bars and a diagonal
    left, right, top, bottom, stroke = 330, 694, 280, 744, 96
    d.rectangle((left, top, left + stroke, bottom), fill="white")
    d.rectangle((right - stroke, top, right, bottom), fill="white")
    d.polygon([(left, top), (left + stroke, top), (right, bottom), (right - stroke, bottom)], fill="white")
    return img


def main():
    img = draw_icon()
    img.save(ICONS / "bitcoin.png")
    img.save(ICONS / "bitcoin.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icons written")


if __name__ == "__main__":
    main()
