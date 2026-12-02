#!/usr/bin/env python3
"""Contract checks on agent outputs, run by the orchestrator right after each agent stage.

  check.py --slug S book        book.yaml against schema (readable list of missing fields)
  check.py --slug S intake      source_index.md, gap_list.md, positioning.md exist and are non-empty
  check.py --slug S outline     outline.json schema, chapter count, word targets sum to words_total ±5%,
                                unique slugs/figure ids, one brief per chapter, style.md banned list, glossary
  check.py --slug S directives  04_edited/directives.json schema, chapter numbers exist
  check.py --slug S audit       claims_verdicts.csv covers every claim id with a legal verdict; patches.json schema
  check.py --slug S cover       cover.svg, sales_page.md sections, pricing.md, premium bonuses
Exit 1 with a one-line reason on the first failing contract.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.metrics import VERDICTS  # noqa: E402
from lib.common import (  # noqa: E402
    BookForgeError, base_parser, load_book, load_json, load_outline, require_book, run_main,
    schema_errors,
)

SALES_SECTIONS = ["the problem", "what the book gives you", "what's inside", "who it's for",
                  "who it's not for", "what's in the bundle", "author note", "faq", "guarantee"]


def _nonempty(p: Path) -> None:
    if not p.exists() or not p.read_text(encoding="utf-8").strip():
        raise BookForgeError(f"{p.parent.name}/{p.name} missing or empty")


def check_intake(slug: str) -> str:
    d = require_book(slug)
    for rel in ("07_qa/source_index.md", "07_qa/gap_list.md", "01_spec/positioning.md"):
        _nonempty(d / rel)
    return "intake outputs present"


def check_outline(slug: str) -> str:
    d = require_book(slug)
    book = load_book(slug)
    o = load_outline(slug)
    ch = o["chapters"]
    problems = []
    if len(ch) != book["chapters"]:
        problems.append(f"outline has {len(ch)} chapters, book.yaml says {book['chapters']}")
    if [c["n"] for c in ch] != list(range(1, len(ch) + 1)):
        problems.append("chapter numbers must run 1..N in order")
    total = sum(c["words_target"] for c in ch)
    if abs(total - book["words_total"]) > 0.05 * book["words_total"]:
        problems.append(f"word targets sum to {total}, not words_total {book['words_total']} ±5%")
    slugs = [c["slug"] for c in ch]
    if len(set(slugs)) != len(slugs):
        problems.append("duplicate chapter slugs")
    figs = [e["id"] for c in ch for e in c["exhibits"]]
    if len(set(figs)) != len(figs):
        problems.append("duplicate exhibit ids")
    for c in ch:
        if not (d / "02_outline" / "briefs" / f"{c['n']:02d}.md").exists():
            problems.append(f"brief 02_outline/briefs/{c['n']:02d}.md missing")
        bad = [x for x in c["must_not_repeat"] if x not in range(1, len(ch) + 1) or x == c["n"]]
        if bad:
            problems.append(f"chapter {c['n']} must_not_repeat has invalid chapters {bad}")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from lib.metrics import promise_mapping_problems

    problems += promise_mapping_problems(o)
    style = d / "01_spec" / "style.md"
    _nonempty(style)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from validate import banned_patterns

    if len(banned_patterns(style.read_text(encoding="utf-8"))) < 5:
        problems.append("style.md '## Banned patterns' needs at least 5 parseable entries")
    _nonempty(d / "01_spec" / "glossary.md")
    if problems:
        raise BookForgeError("; ".join(problems))
    return f"outline ok: {len(ch)} chapters, {total} words, {len(figs)} exhibits"


def check_directives(slug: str) -> str:
    d = require_book(slug)
    o = load_outline(slug)
    data = load_json(d / "04_edited" / "directives.json")
    errs = schema_errors(data, "directives.schema.json")
    if errs:
        raise BookForgeError("directives.json invalid: " + "; ".join(errs[:5]))
    valid = {c["n"] for c in o["chapters"]}
    bad = sorted({x["chapter"] for x in data} - valid)
    if bad:
        raise BookForgeError(f"directives reference chapters that do not exist: {bad}")
    kinds: dict[str, int] = {}
    for x in data:
        kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
    if not data and len(o["chapters"]) >= 3:
        print("warning: 0 directives on a 3+ chapter book; investigate the structural-editor run", file=sys.stderr)
    log = d / "logs" / "04_structural.counts.log"
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps({"count": len(data), "by_kind": kinds}) + "\n", encoding="utf-8")
    return f"directives ok: {len(data)} {kinds}"


def check_audit(slug: str) -> str:
    d = require_book(slug)
    claims_p, verd_p = d / "07_qa" / "claims.csv", d / "07_qa" / "claims_verdicts.csv"
    with claims_p.open(encoding="utf-8", newline="") as f:
        ids = {r["id"] for r in csv.DictReader(f)}
    if not verd_p.exists():
        raise BookForgeError("07_qa/claims_verdicts.csv missing")
    with verd_p.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    need = {"id", "chapter", "sentence", "verdict", "source", "note"}
    if rows and not need <= set(rows[0]):
        raise BookForgeError(f"claims_verdicts.csv needs columns {sorted(need)}")
    seen = {r["id"] for r in rows}
    if ids - seen:
        raise BookForgeError(f"no verdict for claims {sorted(ids - seen)[:10]}")
    bad = [r["id"] for r in rows if r["verdict"] not in VERDICTS]
    if bad:
        raise BookForgeError(f"illegal verdicts on {bad[:10]}")
    patches = load_json(d / "07_qa" / "patches.json")
    errs = schema_errors(patches, "patches.schema.json")
    if errs:
        raise BookForgeError("patches.json invalid: " + "; ".join(errs[:5]))
    removes = [r for r in rows if r["verdict"] in ("false", "unverifiable-remove", "needs-hedge")]
    if removes and not patches:
        raise BookForgeError(f"{len(removes)} claims need removal or hedging but patches.json is empty")
    return f"audit ok: {len(rows)} verdicts, {len(patches)} patches"


def check_cover(slug: str) -> str:
    d = require_book(slug)
    book = load_book(slug)
    pub = d / "08_publish"
    _nonempty(pub / "cover_source" / "cover.svg")
    _nonempty(pub / "pricing.md")
    _nonempty(pub / "sales_page.md")
    headings = [h.strip().lower().replace("’", "'") for h in re.findall(r"^#{1,3}\s+(.*)$", (pub / "sales_page.md").read_text(encoding="utf-8"), re.M)]
    missing = [s for s in SALES_SECTIONS if not any(s in h for h in headings)]
    if missing:
        raise BookForgeError(f"sales_page.md lacks sections: {', '.join(missing)}")
    thumb = pub / "cover_source" / "thumb_check.json"
    if not thumb.exists():
        raise BookForgeError("cover_source/thumb_check.json missing (cover-sales thumb-check must record legibility)")
    if not json.loads(thumb.read_text(encoding="utf-8")).get("legible"):
        raise BookForgeError("cover not legible at 150px after the redraw pass: " + json.loads(thumb.read_text(encoding="utf-8")).get("notes", ""))
    if book["tier"] == "premium" and not any((d / "06_build" / "bonuses").glob("*")):
        raise BookForgeError("tier is premium but 06_build/bonuses/ is empty")
    return "cover and sales outputs ok"


def main() -> int:
    p = base_parser("Contract checks on agent outputs")
    p.add_argument("what", choices=["book", "intake", "outline", "directives", "audit", "cover"])
    a = p.parse_args()
    if a.what == "book":
        load_book(a.slug)
        msg = "book.yaml ok"
    else:
        msg = {"intake": check_intake, "outline": check_outline, "directives": check_directives,
               "audit": check_audit, "cover": check_cover}[a.what](a.slug)
    print(msg)
    return 0


if __name__ == "__main__":
    run_main(main)
