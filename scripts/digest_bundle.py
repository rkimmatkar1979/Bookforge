#!/usr/bin/env python3
"""Concatenate 03_draft/digests/*.json into 03_draft/digest_bundle.json.

Fails if any digest is schema-invalid, over 300 words, missing for an outline
chapter, or if the bundle exceeds 6000 tokens (warns above 4000).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import (  # noqa: E402
    WORD_RE, BookForgeError, base_parser, estimate_tokens, load_json, load_outline,
    require_book, run_main, schema_errors, write_json,
)

MAX_DIGEST_WORDS = 300
MAX_TOKENS = 6000
WARN_TOKENS = 4000


def digest_words(d: dict) -> int:
    def walk(v):
        if isinstance(v, str):
            yield v
        elif isinstance(v, list):
            for x in v:
                yield from walk(x)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("n", "words"):
                    yield from walk(x)
    return sum(len(WORD_RE.findall(s)) for s in walk(d))


def bundle(slug: str) -> dict:
    d = require_book(slug)
    outline = load_outline(slug)
    digests, problems = [], []
    for ch in outline["chapters"]:
        path = d / "03_draft" / "digests" / f"{ch['n']:02d}.json"
        if not path.exists():
            problems.append(f"missing digest for chapter {ch['n']} ({path.name})")
            continue
        dg = load_json(path)
        errs = schema_errors(dg, "digest.schema.json")
        if errs:
            problems.append(f"{path.name}: " + "; ".join(errs))
            continue
        if dg["n"] != ch["n"]:
            problems.append(f"{path.name}: n={dg['n']} but file is for chapter {ch['n']}")
        w = digest_words(dg)
        if w > MAX_DIGEST_WORDS:
            problems.append(f"{path.name}: {w} words (cap {MAX_DIGEST_WORDS}); tighten it")
        digests.append(dg)
    if problems:
        raise BookForgeError("; ".join(problems))

    out = {"slug": slug, "chapters": len(digests), "digests": digests}
    text = json.dumps(out, separators=(",", ":"), ensure_ascii=False)
    tokens = estimate_tokens(text)
    if tokens > MAX_TOKENS:
        raise BookForgeError(f"digest bundle is ~{tokens} tokens (cap {MAX_TOKENS}); digests are too long")
    out["tokens_estimate"] = tokens
    write_json(d / "03_draft" / "digest_bundle.json", out)
    if tokens > WARN_TOKENS:
        print(f"warning: digest bundle ~{tokens} tokens exceeds the {WARN_TOKENS} target", file=sys.stderr)
    return out


def main() -> int:
    a = base_parser(__doc__.splitlines()[0]).parse_args()
    out = bundle(a.slug)
    print(f"digest bundle: {out['chapters']} chapters, ~{out['tokens_estimate']} tokens")
    return 0


if __name__ == "__main__":
    run_main(main)
