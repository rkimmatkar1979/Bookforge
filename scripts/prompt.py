#!/usr/bin/env python3
"""Print the exact prompt the orchestrator passes to one subagent invocation.

The orchestrator never composes agent prompts by hand: it passes this script's stdout
verbatim. That guarantees two design rules:

1. Stable prefix: book.yaml, style.md, glossary.md (and the chapter title list) come
   first, byte-identical for every per-chapter call, so prompt caching applies.
2. Scoped inputs: a chapter-writer prompt contains only its own brief; a line-editor
   prompt only its own chapter's directives.

  prompt.py --slug S --agent chapter-writer --item 3
  prompt.py --slug S --agent asset-builder --item fig-02
  prompt.py --slug S --agent cover-sales [--item thumb-check]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import (  # noqa: E402
    ROOT, BookForgeError, base_parser, load_book, load_json, load_outline, require_book, run_main,
)

AGENTS = ["intake", "architect", "chapter-writer", "structural-editor", "line-editor",
          "fact-auditor", "asset-builder", "cover-sales", "repair"]


def _read(p: Path) -> str:
    if not p.exists():
        raise BookForgeError(f"{p} missing")
    return p.read_text(encoding="utf-8")


def prefix(slug: str, with_style: bool) -> str:
    """Identical bytes for every call of the same shape. Do not template per chapter."""
    d = require_book(slug)
    parts = ["<bookforge-prefix>", "## book.yaml", _read(d / "01_spec" / "book.yaml").rstrip()]
    if with_style:
        parts += ["## style.md", _read(d / "01_spec" / "style.md").rstrip(),
                  "## glossary.md", _read(d / "01_spec" / "glossary.md").rstrip()]
        o = load_outline(slug)
        parts += ["## chapter titles (cross-reference only; never write another chapter's content)"]
        parts += [f"{c['n']}. {c['title']} (#ch-{c['n']:02d})" for c in o["chapters"]]
    parts.append("</bookforge-prefix>")
    return "\n".join(parts) + "\n\n"


def _chapter(slug: str, n: int) -> dict:
    for c in load_outline(slug)["chapters"]:
        if c["n"] == n:
            return c
    raise BookForgeError(f"chapter {n} not in outline")


def build(slug: str, agent: str, item: str | None) -> str:
    d = require_book(slug)
    load_book(slug)
    B = f"books/{slug}"
    if agent == "intake":
        files = sorted(p.name for p in (d / "00_input").glob("*") if p.is_file())
        if not files:
            raise BookForgeError("00_input/ is empty: add source material first")
        tail = [f"Job: {B}. Stage 00_intake.", "Input files:"] + [f"- {B}/00_input/{f}" for f in files]
        return prefix(slug, False) + "\n".join(tail) + "\n"
    if agent == "architect":
        tail = [f"Job: {B}. Stage 01_architect.",
                f"Read: {B}/07_qa/source_index.md, {B}/07_qa/gap_list.md, {B}/01_spec/positioning.md.",
                "Style template (keep its Banned patterns line format): templates/style.md.example"]
        return prefix(slug, False) + "\n".join(tail) + "\n"
    if agent == "chapter-writer":
        n = int(item)
        c = _chapter(slug, n)
        brief = _read(d / "02_outline" / "briefs" / f"{n:02d}.md").rstrip()
        tail = [
            f"Job: {B}. Stage 02_draft. Your chapter: {n}.",
            f"Chapter spec: {json.dumps(c, ensure_ascii=False)}",
            "Your brief:", brief,
            f"Source excerpts you may read: {', '.join(B + '/' + s for s in c['sources']) or '(none)'}",
            f"Write: {B}/03_draft/{n:02d}-{c['slug']}.md and {B}/03_draft/digests/{n:02d}.json",
            f"Log: {B}/logs/02_draft.{n:02d}.log",
        ]
        return prefix(slug, True) + "\n".join(tail) + "\n"
    if agent == "structural-editor":
        tail = [f"Job: {B}. Stage 04_structural.",
                f"Read only: {B}/02_outline/outline.json and {B}/03_draft/digest_bundle.json.",
                f"Write: {B}/04_edited/directives.json. Log: {B}/logs/04_structural.log"]
        return prefix(slug, False) + "\n".join(tail) + "\n"
    if agent == "line-editor":
        n = int(item)
        c = _chapter(slug, n)
        dpath = d / "04_edited" / "directives.json"
        directives = [x for x in load_json(dpath) if x["chapter"] == n] if dpath.exists() else []
        tail = [
            f"Job: {B}. Stage 05_line_edit. Your chapter: {n}.",
            f"Read: {B}/03_draft/{n:02d}-{c['slug']}.md",
            f"Directives for this chapter ({len(directives)}): {json.dumps(directives, ensure_ascii=False)}",
            f"Write: {B}/04_edited/{n:02d}-{c['slug']}.md. Log: {B}/logs/05_line_edit.{n:02d}.log",
        ]
        return prefix(slug, True) + "\n".join(tail) + "\n"
    if agent == "fact-auditor":
        tail = [f"Job: {B}. Stage 07_fact_audit.",
                f"Read only: {B}/07_qa/claims.csv (and {B}/00_input/* to check source-document claims).",
                f"Write: {B}/07_qa/claims_verdicts.csv and {B}/07_qa/patches.json. Log: {B}/logs/07_fact_audit.log"]
        return prefix(slug, False) + "\n".join(tail) + "\n"
    if agent == "asset-builder":
        if not item:
            raise BookForgeError("asset-builder needs --item fig-NN")
        for c in load_outline(slug)["chapters"]:
            for ex in c["exhibits"]:
                if ex["id"] == item:
                    tail = [f"Job: {B}. Stage 09_figures. Your figure: {item}.",
                            f"Exhibit: {json.dumps(ex, ensure_ascii=False)}",
                            f"Appears in chapter {c['n']}: {c['title']}",
                            f"Write: {B}/05_assets/{item}.svg. Log: {B}/logs/09_figures.{item}.log"]
                    return prefix(slug, True) + "\n".join(tail) + "\n"
        raise BookForgeError(f"no exhibit {item} in outline")
    if agent == "cover-sales":
        mode = item or "create"
        tail = [f"Job: {B}. Stage 13_cover_sales. Mode: {mode}.",
                f"Read: {B}/01_spec/positioning.md, {B}/03_draft/digest_bundle.json, {B}/02_outline/outline.json (titles and takeaways only)."]
        if mode == "thumb-check":
            tail.append(f"Read {B}/08_publish/cover-thumb-150.png. If title or author is not legible at 150px, rewrite {B}/08_publish/cover_source/cover.svg; otherwise change nothing.")
        tail.append(f"Log: {B}/logs/13_cover_sales.log")
        return prefix(slug, False) + "\n".join(tail) + "\n"
    if agent == "repair":
        rep = load_json(d / "07_qa" / "validation.json")
        fails = rep.get("blocking_failures", [])
        files = sorted({f for x in fails for f in x["files"]})
        tail = [f"Job: {B}. Stage {item or '12_validate'} repair.",
                f"Blocking failures: {json.dumps(fails, ensure_ascii=False)}",
                "You may edit only these files: " + (", ".join(f"{B}/{f}" for f in files) or "(none: write the gate note and stop)"),
                f"Log: {B}/logs/repair.log"]
        return prefix(slug, False) + "\n".join(tail) + "\n"
    raise BookForgeError(f"unknown agent '{agent}'")


def main() -> int:
    p = base_parser(__doc__.splitlines()[0])
    p.add_argument("--agent", required=True, choices=AGENTS)
    p.add_argument("--item", help="chapter number, figure id, or mode")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(build(a.slug, a.agent, a.item))
    return 0


if __name__ == "__main__":
    run_main(main)
