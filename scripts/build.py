#!/usr/bin/env python3
"""Build 06_build/book.pdf (Pandoc -> Typst) and 06_build/book.epub (Pandoc) from
06_build/manuscript.md.

trim: screen = A5, symmetric margins, coloured clickable links.
      6x9 / 7x10 = mirrored inside/outside gutters for print-on-demand.
Flags: --pdf-only, --epub-only.
"""
from __future__ import annotations


import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import (  # noqa: E402
    TEMPLATES, BookForgeError, base_parser, find_tool, load_book, require_book, run_main,
    write_json,
)

# width, height in inches
BODY_MARKER = '#include "body.typ"'
TRIMS = {"screen": (5.83, 8.27), "6x9": (6.0, 9.0), "7x10": (7.0, 10.0)}


def _run(cmd: list[str], cwd: Path, what: str) -> None:
    r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip().splitlines()
        tail = " | ".join(msg[-6:]) if msg else f"exit {r.returncode}"
        raise BookForgeError(f"{what} failed: {tail}")


def build_pdf(slug: str) -> Path:
    d = require_book(slug)
    book = load_book(slug)
    out = d / "06_build"
    ms = out / "manuscript.md"
    if not ms.exists():
        raise BookForgeError("06_build/manuscript.md missing; run assemble.py first")
    w, h = TRIMS[book["trim"]]
    write_json(out / "build_config.json", {
        "title": book["title"],
        "subtitle": book.get("subtitle", ""),
        "author": book["pen_name"],
        "publisher": book.get("publisher", ""),
        "lang": book.get("lang", "en"),
        "trim": book["trim"],
        "page_width_in": w,
        "page_height_in": h,
    })
    _run([find_tool("pandoc"), "manuscript.md", "-f", "markdown", "-t", "typst", "-o", "body.typ"], out, "pandoc (typst)")
    # Inline the body (rather than #include) so it sees the template's helper functions.
    template = (TEMPLATES / "book.typ").read_text(encoding="utf-8")
    if BODY_MARKER not in template:
        raise BookForgeError(f"templates/book.typ lacks the line {BODY_MARKER!r}")
    body = (out / "body.typ").read_text(encoding="utf-8")
    (out / "book.typ").write_text(template.replace(BODY_MARKER, body), encoding="utf-8")
    pdf = out / "book.pdf"
    _run([find_tool("typst"), "compile", "--root", str(d), "book.typ", "book.pdf"], out, "typst compile")
    return pdf


def build_epub(slug: str) -> Path:
    d = require_book(slug)
    load_book(slug)
    out = d / "06_build"
    if not (out / "manuscript.md").exists():
        raise BookForgeError("06_build/manuscript.md missing; run assemble.py first")
    cmd = [
        find_tool("pandoc"), "manuscript.md", "-f", "markdown", "-o", "book.epub",
        "--toc", "--toc-depth=1", "--split-level=1",
        "--css", str(TEMPLATES / "epub.css"), "--resource-path", str(out),
    ]
    cover = d / "08_publish" / "cover.png"
    if cover.exists():
        cmd += ["--epub-cover-image", str(cover)]
    _run(cmd, out, "pandoc (epub)")
    return out / "book.epub"


def main() -> int:
    p = base_parser(__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--pdf-only", action="store_true")
    g.add_argument("--epub-only", action="store_true")
    a = p.parse_args()
    if not a.epub_only:
        print(f"built {build_pdf(a.slug)}")
    if not a.pdf_only:
        print(f"built {build_epub(a.slug)}")
    return 0


if __name__ == "__main__":
    run_main(main)
