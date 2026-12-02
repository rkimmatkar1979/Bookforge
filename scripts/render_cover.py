#!/usr/bin/env python3
"""Render 08_publish/cover_source/cover.svg (layered SVG from cover-sales) to PNG with Typst:

  08_publish/cover.png            1600x2560 (Gumroad)
  08_publish/cover@2x.png         3200x5120 (retina)
  08_publish/cover-thumb-150.png  150x240   (legibility check: cover-sales reads this back)
"""
from __future__ import annotations

import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import BookForgeError, base_parser, find_tool, require_book, run_main  # noqa: E402

# 5in x 8in page; pixels = inches * ppi
RENDERS = {"cover.png": (320, (1600, 2560)), "cover@2x.png": (640, (3200, 5120)), "cover-thumb-150.png": (30, (150, 240))}


def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise BookForgeError(f"{path.name} is not a PNG")
    return struct.unpack(">II", head[16:24])


def render(slug: str) -> dict:
    d = require_book(slug)
    src = d / "08_publish" / "cover_source" / "cover.svg"
    if not src.exists():
        raise BookForgeError("08_publish/cover_source/cover.svg missing (cover-sales must write it)")
    text = src.read_text(encoding="utf-8")
    if 'id="layer-' not in text:
        print("warning: cover.svg has no <g id=\"layer-...\"> groups", file=sys.stderr)
    typ = src.parent / "_render.typ"
    typ.write_text('#set page(width: 5in, height: 8in, margin: 0pt)\n#image("cover.svg", width: 100%, height: 100%, fit: "stretch")\n', encoding="utf-8")
    out = {}
    for name, (ppi, expected) in RENDERS.items():
        target = d / "08_publish" / name
        r = subprocess.run(stdin=subprocess.DEVNULL, args=[find_tool("typst"), "compile", "--ppi", str(ppi), "--format", "png", str(typ), str(target)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise BookForgeError(f"typst cover render failed: {r.stderr.strip()[-300:]}")
        size = png_size(target)
        if size != expected:
            raise BookForgeError(f"{name} is {size[0]}x{size[1]}, expected {expected[0]}x{expected[1]}")
        out[name] = size
    typ.unlink()
    return out


def main() -> int:
    a = base_parser(__doc__.splitlines()[0]).parse_args()
    for name, (w, h) in render(a.slug).items():
        print(f"rendered 08_publish/{name} {w}x{h}")
    return 0


if __name__ == "__main__":
    run_main(main)
