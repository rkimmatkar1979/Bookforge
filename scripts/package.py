#!/usr/bin/env python3
"""Stage 14: zip the sellable bundle -> 06_build/<slug>-v<version>.zip.

If 08_publish/cover.png exists and is newer than book.epub, the EPUB is rebuilt with
the cover embedded. Then the full 10-KPI validation runs again with the cover
sub-checks required (KPI 1: 12/12). Packaging refuses on any blocking floor, and on
the KPI 9 cost floor unless --accept-over-budget is given (by you, not the pipeline).
Bundle: book.pdf, book.epub, bonuses/* (premium), cover.png.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import validate  # noqa: E402
from lib.common import BookForgeError, base_parser, load_book, require_book, run_main  # noqa: E402


def package(slug: str, accept_over_budget: bool = False) -> Path:
    d = require_book(slug)
    book = load_book(slug)
    b = d / "06_build"
    pdf, epub, cover = b / "book.pdf", b / "book.epub", d / "08_publish" / "cover.png"
    for f in (pdf, epub):
        if not f.exists():
            raise BookForgeError(f"{f.relative_to(d)} missing; re-run 11_build")
    if cover.exists() and cover.stat().st_mtime > epub.stat().st_mtime:
        build.build_epub(slug)
    rep = validate.validate(slug, require_cover=True)
    if not rep["ok"]:
        raise BookForgeError("final validation fails: " + "; ".join(
            f"KPI {f['kpi']} {f['check']}: {f['detail'][:80]}" for f in rep["blocking_failures"][:4]))
    if not accept_over_budget:
        over = [f for f in rep["warnings"] if f["kpi"] == 9 and f["check"] == "cost"]
        if over:
            raise BookForgeError(over[0]["detail"].split(";")[0] + "; re-run with --accept-over-budget to ship anyway")
    stem = f"{slug}-v{book.get('version', '1.0')}"
    out = b / f"{stem}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(pdf, f"{stem}/{slug}.pdf")
        z.write(epub, f"{stem}/{slug}.epub")
        if cover.exists():
            z.write(cover, f"{stem}/cover.png")
        for f in sorted((b / "bonuses").glob("*")):
            if f.is_file():
                z.write(f, f"{stem}/bonuses/{f.name}")
    return out


def main() -> int:
    p = base_parser(__doc__.splitlines()[0])
    p.add_argument("--accept-over-budget", action="store_true", help="ship although KPI 9's cost floor is exceeded")
    a = p.parse_args()
    print(f"packaged {package(a.slug, a.accept_over_budget)}")
    return 0


if __name__ == "__main__":
    run_main(main)
