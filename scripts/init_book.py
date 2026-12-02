#!/usr/bin/env python3
"""Scaffold books/<slug>/: folders, 01_spec/book.yaml from the example, state.json.

Safe to re-run: existing book.yaml and state.json are never overwritten.
--fixture NAME seeds 00_input/ and book.yaml from tests/fixtures/NAME (for smoke runs).
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import state  # noqa: E402
from lib.common import ROOT, TEMPLATES, BookForgeError, base_parser, book_dir, run_main  # noqa: E402

FOLDERS = [
    "00_input", "01_spec", "02_outline/briefs", "03_draft/digests", "04_edited",
    "05_assets", "06_build/bonuses", "07_qa", "08_publish/cover_source", "logs",
]


def init(slug: str, fixture: str | None = None) -> Path:
    d = book_dir(slug)
    for f in FOLDERS:
        (d / f).mkdir(parents=True, exist_ok=True)

    spec = d / "01_spec" / "book.yaml"
    if fixture:
        src = ROOT / "tests" / "fixtures" / fixture
        if not src.is_dir():
            raise BookForgeError(f"fixture '{fixture}' not found under tests/fixtures/")
        for item in (src / "00_input").glob("*"):
            target = d / "00_input" / item.name
            if not target.exists():
                shutil.copy2(item, target)
        example = (src / "01_spec" / "book.yaml").read_text(encoding="utf-8")
    else:
        example = (TEMPLATES / "book.yaml.example").read_text(encoding="utf-8")
    if not spec.exists():
        spec.write_text(re.sub(r"(?m)^slug:.*$", f"slug: {slug}", example, count=1), encoding="utf-8")

    if not (d / "state.json").exists():
        with state.lock(slug):
            state.save(slug, state.initial_state(slug))
    return d


def main() -> int:
    p = base_parser("Scaffold a BookForge job folder")
    p.add_argument("--fixture", help="seed inputs from tests/fixtures/<name>")
    a = p.parse_args()
    d = init(a.slug, a.fixture)
    print(f"created {d}")
    print(f"next: put sources in {d / '00_input'}, edit {d / '01_spec' / 'book.yaml'}, run /make-book {a.slug}")
    return 0


if __name__ == "__main__":
    run_main(main)
