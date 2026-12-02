#!/usr/bin/env python3
"""Write 07_qa/GATE.md for the gate that is blocking the pipeline and mark state blocked.

  gate.py --slug S            the approval gate state.py next reports
  gate.py --slug S --repair   repair cap reached at 12_validate: list failures, stop
GATE.md stays under 30 lines: which gate, files to read, decisions, flagged items, resume command.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import human_edits  # noqa: E402
import state  # noqa: E402
from lib.common import BookForgeError, base_parser, load_book, require_book, run_main  # noqa: E402

MAX_LINES = 30


def _bullets(path: Path, n: int) -> list[str]:
    if not path.exists():
        return [f"- ({path.name} missing)"]
    items = [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if re.match(r"\s*(?:[-*]|\d+\.)\s", l)]
    out = [f"- {re.sub(r'^(?:[-*]|\d+\.)\s*', '', i)[:140]}" for i in items[:n]]
    if len(items) > n:
        out.append(f"- ...and {len(items) - n} more in {path.name}")
    return out or ["- (none)"]


def gate_sources(slug: str, d: Path) -> tuple[str, list[str], list[str], list[str]]:
    look = ["07_qa/gap_list.md", "07_qa/source_index.md", "01_spec/positioning.md"]
    decide = [
        "Proceed with these sources: approve.",
        f"Add sources: drop files in 00_input/, then `python scripts/state.py --slug {slug} reset --from 00_intake`.",
        "Change scope: edit 01_spec/book.yaml (promise, chapters, words_total), then reset as above.",
    ]
    return "Gate 1 of 3: source gaps", look, decide, _bullets(d / "07_qa" / "gap_list.md", 8)


def gate_outline(slug: str, d: Path):
    book = load_book(slug)
    look = ["02_outline/outline.json", "02_outline/briefs/", "01_spec/style.md", "01_spec/glossary.md"]
    decide = [
        "Approve the outline and style guide (highest-leverage decision in the pipeline).",
        "Or edit those files directly now (they are yours at this gate), then approve.",
        f"Or regenerate: `python scripts/state.py --slug {slug} reset --from 01_architect`.",
    ]
    flags = []
    try:
        o = json.loads((d / "02_outline" / "outline.json").read_text(encoding="utf-8"))
        total = sum(c["words_target"] for c in o["chapters"])
        flags.append(f"- {len(o['chapters'])} chapters, {total} target words (book.yaml: {book['words_total']})")
        for c in o["chapters"]:
            if not c["sources"]:
                flags.append(f"- chapter {c['n']} '{c['title']}' has no source material")
        flags.append(f"- {sum(len(c['exhibits']) for c in o['chapters'])} figures requested")
    except (OSError, ValueError, KeyError) as e:
        flags.append(f"- outline.json unreadable: {e}")
    return "Gate 2 of 3: outline and style", look, decide, flags[:10]


def gate_final(slug: str, d: Path):
    look = ["06_build/book.pdf (read end to end)", "06_build/book.epub", "08_publish/cover.png",
            "08_publish/cover-thumb-150.png", "08_publish/sales_page.md", "08_publish/pricing.md"]
    decide = [
        "Approve book, cover and sales copy: the next run packages the bundle.",
        f"Text problem: fix upstream (brief/style) and `python scripts/state.py --slug {slug} reset --from <stage>`.",
        f"Cover/sales only: `python scripts/state.py --slug {slug} reset --from 13_cover_sales`.",
    ]
    flags = []
    v = d / "07_qa" / "validation.json"
    if v.exists():
        rep = json.loads(v.read_text(encoding="utf-8"))
        flags += [f"- KPI {w['kpi']} {w['check']}: {w['detail'][:110]}" for w in rep.get("warnings", [])]
    cv = d / "07_qa" / "claims_verdicts.csv"
    if cv.exists():
        with cv.open(encoding="utf-8", newline="") as f:
            counts: dict[str, int] = {}
            for r in csv.DictReader(f):
                counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        flags.append("- claim verdicts: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    mp = d / "07_qa" / "metrics.json"
    if mp.exists():
        m = json.loads(mp.read_text(encoding="utf-8"))
        s = m["summary"]
        flags.insert(0, f"- KPIs: floors {sum(k['floor'] for k in s)}/10, targets {sum(k['target'] for k in s)}/10. "
                        "Misses: " + (", ".join(f"{k['kpi']} {k['name']}" for k in s if not k['target']) or "none")
                        + ". Full scorecard: 07_qa/metrics.json")
    for p in sorted((d / "03_draft" / "digests").glob("*.json")):
        un = json.loads(p.read_text(encoding="utf-8")).get("unresolved", [])
        if un:
            flags.append(f"- chapter {p.stem} unresolved: {'; '.join(un)[:120]}")
    return "Gate 3 of 3: final read", look, decide, flags[:10]


def gate_repair(slug: str, d: Path):
    look = ["07_qa/validation.json", "logs/repair.log"]
    decide = [
        "Validation still fails after 2 repair attempts. Fix the cause upstream (chapter, brief, template).",
        f"Then `python scripts/state.py --slug {slug} reset --from 10_assemble` (or an earlier stage).",
    ]
    flags = []
    v = d / "07_qa" / "validation.json"
    if v.exists():
        rep = json.loads(v.read_text(encoding="utf-8"))
        flags = [f"- {f['check']}: {f['detail'][:140]}" for f in rep.get("blocking_failures", [])]
    return "Blocked: validation repair cap reached", look, decide, flags[:10]


def write_gate(slug: str, repair: bool = False) -> Path:
    d = require_book(slug)
    if repair:
        title, look, decide, flags = gate_repair(slug, d)
        state.mark(slug, "12_validate", "blocked", gate="repair_cap", note="repair cap reached")
        resume = f"/make-book {slug}   (after fixing and resetting)"
    else:
        nxt = state.next_stage(slug)
        if nxt["action"] != "gate":
            raise BookForgeError("no gate is pending")
        fn = {"sources_approved": gate_sources, "outline_approved": gate_outline, "final_read": gate_final}[nxt["gate"]]
        title, look, decide, flags = fn(slug, d)
        state.mark(slug, nxt["before"], "blocked", gate=nxt["gate"])
        human_edits.snapshot(slug, nxt["gate"])
        resume = f"/make-book {slug} approve"
    lines = [f"# {title}", "", "Look at:"] + [f"- {slug}/{p}" for p in look]
    lines += ["", "Decide:"] + [f"{i}. {x}" for i, x in enumerate(decide, 1)]
    lines += ["", "Flagged:"] + flags + ["", f"Resume: `{resume}`"]
    if len(lines) > MAX_LINES:
        keep = MAX_LINES - 3
        lines = lines[:keep] + ["- (more flags truncated)", "", f"Resume: `{resume}`"]
    out = d / "07_qa" / "GATE.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    p = base_parser(__doc__.splitlines()[0])
    p.add_argument("--repair", action="store_true")
    a = p.parse_args()
    out = write_gate(a.slug, a.repair)
    print(out.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    run_main(main)
