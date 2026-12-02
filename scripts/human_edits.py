#!/usr/bin/env python3
"""KPI 6.5 Human edit rate: how much you change the pipeline's output while a gate is open.

gate.py calls snapshot() when it opens a gate; state.approve() and state.reset() call
measure(), which diffs the current files against the snapshot (word-level) and appends a
record to 07_qa/human_edits.json.

  human_edits.py --slug S        print the recorded edit rates
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import metrics as M  # noqa: E402
from lib.common import base_parser, book_dir, run_main, write_json  # noqa: E402

# Files a human may legitimately edit while each gate is open.
WATCH = {
    "sources_approved": ["01_spec/book.yaml"],
    "outline_approved": ["01_spec/book.yaml", "02_outline/outline.json", "02_outline/briefs/*.md",
                         "01_spec/style.md", "01_spec/glossary.md"],
    "final_read": ["01_spec/book.yaml", "04_edited/[0-9]*.md", "08_publish/sales_page.md", "08_publish/pricing.md"],
}


def _snapdir(d: Path, gate: str) -> Path:
    return d / "07_qa" / "gate_snapshots" / gate


def _files(d: Path, gate: str) -> list[Path]:
    out = []
    for pattern in WATCH.get(gate, []):
        out += sorted(d.glob(pattern))
    return [p for p in out if p.is_file()]


def snapshot(slug: str, gate: str) -> int:
    d = book_dir(slug)
    snap = _snapdir(d, gate)
    if snap.exists():
        shutil.rmtree(snap)
    files = _files(d, gate)
    for f in files:
        rel = f.relative_to(d)
        (snap / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, snap / rel)
    return len(files)


def measure(slug: str, gate: str, event: str) -> dict | None:
    d = book_dir(slug)
    snap = _snapdir(d, gate)
    if not snap.exists():
        return None
    before = {p.relative_to(snap).as_posix(): p for p in snap.rglob("*") if p.is_file()}
    after = {p.relative_to(d).as_posix(): p for p in _files(d, gate)}
    total_before = changed = 0
    per_file, words_by_file = {}, {}
    for rel in sorted(set(before) | set(after)):
        a = before[rel].read_text(encoding="utf-8") if rel in before else ""
        b = after[rel].read_text(encoding="utf-8") if rel in after else ""
        r = M.edit_rate(a, b)
        total_before += r["words_before"]
        changed += r["changed"]
        words_by_file[rel] = r["words_before"]
        if r["changed"]:
            per_file[rel] = r
    rec = {"gate": gate, "event": event, "words_reviewed": total_before, "words_changed": changed,
           "rate": round(changed / total_before, 4) if total_before else 0.0, "files_changed": per_file,
           "words_by_file": words_by_file}
    log = d / "07_qa" / "human_edits.json"
    data = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
    data.append(rec)
    write_json(log, data)
    shutil.rmtree(snap)
    return rec


PROSE_PREFIXES = ("04_edited/", "08_publish/")


def summary(slug: str) -> dict:
    """KPI 10: edit rates split into outline/spec files and chapter prose."""
    log = book_dir(slug) / "07_qa" / "human_edits.json"
    data = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
    tot = {"outline": [0, 0], "prose": [0, 0]}
    for r in data:
        for rel, f in r.get("files_changed", {}).items():
            tot["prose" if rel.startswith(PROSE_PREFIXES) else "outline"][1] += f["changed"]
        for rel, words in r.get("words_by_file", {}).items():
            tot["prose" if rel.startswith(PROSE_PREFIXES) else "outline"][0] += words
    rate = lambda k: round(tot[k][1] / tot[k][0], 4) if tot[k][0] else 0.0  # noqa: E731
    return {"outline_rate": rate("outline"), "prose_rate": rate("prose"),
            "words_changed": sum(v[1] for v in tot.values()),
            "by_gate": [{"gate": r["gate"], "event": r["event"], "rate": r["rate"]} for r in data]}


def main() -> int:
    a = base_parser(__doc__.splitlines()[0]).parse_args()
    print(json.dumps(summary(a.slug), indent=2))
    return 0


if __name__ == "__main__":
    run_main(main)
