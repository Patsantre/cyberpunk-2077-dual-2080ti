#!/usr/bin/env python3
"""Verify that GPU1 supplied the central crop of the presented frame (Pillow required)."""

import hashlib
import json
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parent
record = json.loads((root.parent / "pixel-checks-4k.json").read_text())["split-a"]
x0, x1 = record["x"]
y0, y1 = record["y"]

with (
    Image.open(root / "presented.png") as frame,
    Image.open(root / "gpu1-right.png") as tile,
):
    if (frame.mode, tile.mode, frame.size, tile.size) != (
        "RGB",
        "RGB",
        (3840, 2160),
        (1920, 2160),
    ):
        raise SystemExit("Unexpected audit image format")
    on_screen = frame.crop((x0, y0, x1, y1)).tobytes()
    tile_origin = frame.width - tile.width
    on_worker = tile.crop((x0 - tile_origin, y0, x1 - tile_origin, y1)).tobytes()

digest = hashlib.sha256(on_screen).hexdigest()
if (x1 - x0) * (y1 - y0) != record["identical_pixels"] or on_worker != on_screen:
    raise SystemExit("The pixel regions differ")
if digest != record["gpu1_sha256"] or digest != record["presented_sha256"]:
    raise SystemExit("Pixel hash differs from the recorded experiment")
print(f"{len(on_screen) // 3:,} identical RGB pixels; SHA-256 {digest}")
