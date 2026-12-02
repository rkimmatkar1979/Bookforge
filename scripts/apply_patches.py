#!/usr/bin/env python3
"""Apply 07_qa/patches.json to 04_edited/*.md. All-or-nothing.

Each patch is {file, find, replace, reason}. `file` is a chapter number or a path
inside 04_edited/. `find` is matched with whitespace (and line-wrap / blockquote
markers) treated as flexible. If any `find` is absent or matches more than once,
nothing is written and the script exits non-zero.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import (  # noqa: E402
    BookForgeError, base_parser, chapter_files, load_json, require_book, run_main,
    schema_errors,
)


def find_regex(find: str) -> re.Pattern:
    tokens = find.split()
    return re.compile(r"\s+(?:>\s*)?".join(re.escape(t) for t in tokens))


def resolve(d: Path, ref) -> Path:
    edited = d / "04_edited"
    if isinstance(ref, int) or (isinstance(ref, str) and ref.isdigit()):
        files = chapter_files(edited)
        if int(ref) not in files:
            raise BookForgeError(f"patch targets chapter {ref} but no 04_edited/{int(ref):02d}-*.md exists")
        return files[int(ref)]
    p = (d / ref).resolve()
    if not p.is_file():
        p = (edited / Path(ref).name).resolve()
    if edited.resolve() != p.parent or not p.is_file():
        raise BookForgeError(f"patch file '{ref}' is not a chapter in 04_edited/")
    return p


def apply(slug: str, dry_run: bool = False) -> int:
    d = require_book(slug)
    path = d / "07_qa" / "patches.json"
    if not path.exists():
        raise BookForgeError("07_qa/patches.json missing (fact-auditor must write it, even as [])")
    patches = load_json(path)
    if isinstance(patches, dict):
        patches = patches.get("patches", [])
    errs = schema_errors(patches, "patches.schema.json")
    if errs:
        raise BookForgeError("patches.json invalid: " + "; ".join(errs))

    texts: dict[Path, str] = {}
    problems = []
    for i, p in enumerate(patches, 1):
        try:
            f = resolve(d, p["file"])
        except BookForgeError as e:
            problems.append(f"patch {i}: {e}")
            continue
        text = texts.setdefault(f, f.read_text(encoding="utf-8"))
        rx = find_regex(p["find"])
        hits = list(rx.finditer(text))
        if len(hits) == 0:
            problems.append(f"patch {i}: find string not present in {f.name}: {p['find'][:60]!r}")
        elif len(hits) > 1:
            problems.append(f"patch {i}: find string is ambiguous ({len(hits)} matches) in {f.name}")
        else:
            m = hits[0]
            texts[f] = text[: m.start()] + p["replace"] + text[m.end():]
    if problems:
        raise BookForgeError("aborted, no files changed: " + "; ".join(problems))
    if not dry_run:
        for f, text in texts.items():
            f.write_text(text, encoding="utf-8")
        log = d / "logs" / "08_patch.log"
        log.parent.mkdir(exist_ok=True)
        with log.open("a", encoding="utf-8") as fh:
            fh.write(f"applied {len(patches)} patches to {len(texts)} files\n")
    return len(patches)


def main() -> int:
    p = base_parser(__doc__.splitlines()[0])
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    n = apply(a.slug, a.dry_run)
    print(f"patches: {n} {'checked' if a.dry_run else 'applied'}")
    return 0


if __name__ == "__main__":
    run_main(main)
