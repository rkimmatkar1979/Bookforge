#!/usr/bin/env python3
"""Extract checkable claims from 04_edited/*.md into 07_qa/claims.csv.

Columns: id,chapter,sentence,kind. `sentence` is verbatim chapter text (whitespace
collapsed) so the fact-auditor can use it as a patch `find` string. `kind` is a
'|'-joined subset of: number, date, entity, citation, superlative, causal, forbidden.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import (  # noqa: E402
    BookForgeError, base_parser, chapter_files, load_book, normalize_ws, require_book, run_main,
)

MONTHS = r"(January|February|March|April|May|June|July|August|September|October|November|December)"
PATTERNS = {
    "date": re.compile(rf"\b(1[5-9]\d\d|20\d\d)\b|\b{MONTHS}\s+\d{{1,2}}\b|\b\d{{1,2}}\s+{MONTHS}\b"),
    "number": re.compile(r"\b\d+(?:[.,]\d+)?\s?%|\b\d+(?:[.,]\d+)*\b|\b(half|twice|double[sd]?|triple[sd]?|percent|dozen|million|billion|thousand)\b", re.I),
    "citation": re.compile(r"\[\^[^\]]+\]|\b(according to|studies|study|research(?:ers)?|survey|data show|found that|reported)\b", re.I),
    "superlative": re.compile(r"\b(most|least|best|worst|only|always|never|every|all|first|largest|smallest|fastest|biggest|guarantee[sd]?|proven)\b|\b\w{3,}est\b", re.I),
    "causal": re.compile(r"\b(because|causes?|caused|leads? to|led to|results? in|due to|therefore|thus|drives?|prevents?|increases?|reduces?|improves?)\b", re.I),
}
NOT_SUPERLATIVE = {"interest", "forest", "honest", "harvest", "request", "test", "rest", "best-known", "suggest", "latest", "nest", "west", "pest", "guest", "chest", "contest", "invest", "protest", "modest", "digest", "manifest", "earnest", "quest", "arrest"}
# Multi-word capitalised names or acronyms, not at sentence start.
ENTITY_RE = re.compile(r"(?<=[a-z,;:] )([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+|[A-Z]{2,})\b")


def paragraphs(text: str):
    """Yield prose paragraphs: skip headings, figures, raw blocks, footnote defs, rules."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    for block in re.split(r"\n\s*\n", text):
        b = block.strip()
        if not b or b.startswith(("#", "![", "[^", "---", ":::", "|")):
            continue
        b = re.sub(r"^>\s?", "", b, flags=re.M)
        b = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", b, flags=re.M)
        yield normalize_ws(b)


def split_sentences(par: str) -> list[str]:
    """Split on terminal punctuation, keeping a trailing [^n] marker with its sentence."""
    parts, cur = [], 0
    for m in re.finditer(r"[.!?](\[\^[^\]]+\])?(?=\s+[A-Z\"“(\[])", par):
        parts.append(par[cur:m.end()].strip())
        cur = m.end()
    parts.append(par[cur:].strip())
    return [p for p in parts if len(p) > 1]


def classify(sentence: str, forbidden: list[str]) -> list[str]:
    kinds = []
    for kind, rx in PATTERNS.items():
        hits = [m.group(0) for m in rx.finditer(sentence)]
        if kind == "superlative":
            hits = [h for h in hits if h.lower() not in NOT_SUPERLATIVE]
        if hits:
            kinds.append(kind)
    if ENTITY_RE.search(sentence):
        kinds.append("entity")
    low = sentence.lower()
    for topic in forbidden:
        words = [w for w in re.findall(r"[a-z]{4,}", topic.lower())]
        if words and any(re.search(rf"\b{re.escape(w[:-1] if w.endswith('s') else w)}", low) for w in words):
            kinds.append("forbidden")
            break
    return kinds


def extract(slug: str) -> list[dict]:
    d = require_book(slug)
    book = load_book(slug)
    files = chapter_files(d / "04_edited")
    if not files:
        raise BookForgeError("no chapters in 04_edited/")
    rows, i = [], 0
    for n, path in sorted(files.items()):
        for par in paragraphs(path.read_text(encoding="utf-8")):
            for s in split_sentences(par):
                kinds = classify(s, book.get("forbidden_claims", []))
                # a bare count/superlative is weak evidence; require a citation/date/entity/causal/
                # forbidden signal, or two independent signals.
                strong = {"citation", "date", "entity", "forbidden"} & set(kinds)
                if strong or len(kinds) >= 2:
                    i += 1
                    rows.append({"id": f"c{i:04d}", "chapter": n, "sentence": s, "kind": "|".join(kinds)})
    out = d / "07_qa" / "claims.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "chapter", "sentence", "kind"])
        w.writeheader()
        w.writerows(rows)
    return rows


def main() -> int:
    a = base_parser(__doc__.splitlines()[0]).parse_args()
    rows = extract(a.slug)
    print(f"claims: {len(rows)} rows -> 07_qa/claims.csv")
    return 0


if __name__ == "__main__":
    run_main(main)
