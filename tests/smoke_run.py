#!/usr/bin/env python3
"""Deterministic stand-in for /make-book, used by tests and for demos without LLM cost.

It follows the same control flow as .claude/commands/make-book.md (state.py next ->
run stage -> contract check -> mark done -> stop at gates -> repair loop), but each
agent stage is simulated by copying the tiny-book fixture's pre-made outputs.

  python tests/smoke_run.py --slug smoke            run until the next gate
  python tests/smoke_run.py --slug smoke --approve  approve the waiting gate, then continue
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "tiny-book"
sys.path.insert(0, str(ROOT / "scripts"))
import state  # noqa: E402
from lib.common import book_dir, load_outline  # noqa: E402


SIM_TOKENS = 1000  # simulated agents report a nominal, estimated token count


class Crash(Exception):
    """Simulated process kill mid-stage."""


def script(name: str, slug: str, *args: str) -> None:
    r = subprocess.run(stdin=subprocess.DEVNULL, args=[sys.executable, str(ROOT / "scripts" / name), "--slug", slug, *args],
                       capture_output=True, text=True, env=os.environ.copy())
    if r.returncode != 0:
        raise RuntimeError(f"{name} failed: {r.stderr.strip()}")


def cp(rel_src: str, d: Path, rel_dst: str | None = None) -> None:
    dst = d / (rel_dst or rel_src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(FIX / rel_src, dst)


# ---- simulated agents (each writes only its declared outputs)

def agent(name: str, slug: str, item=None) -> None:
    d = book_dir(slug)
    if name == "intake":
        for r in ("07_qa/source_index.md", "07_qa/gap_list.md", "01_spec/positioning.md"):
            cp(r, d)
    elif name == "architect":
        for r in ("02_outline/outline.json", "01_spec/style.md", "01_spec/glossary.md"):
            cp(r, d)
        for b in (FIX / "02_outline" / "briefs").glob("*.md"):
            cp(f"02_outline/briefs/{b.name}", d)
    elif name == "chapter-writer":
        src = next((FIX / "04_edited").glob(f"{item:02d}-*.md"))
        cp(f"04_edited/{src.name}", d, f"03_draft/{src.name}")
        cp(f"03_draft/digests/{item:02d}.json", d)
    elif name == "structural-editor":
        cp("04_edited/directives.json", d)
    elif name == "line-editor":
        src = next((d / "03_draft").glob(f"{item:02d}-*.md"))
        shutil.copy2(src, d / "04_edited" / src.name)
    elif name == "fact-auditor":
        patches = json.loads((FIX / "07_qa" / "patches.json").read_text(encoding="utf-8"))
        finds = [p["find"] for p in patches]
        with (d / "07_qa" / "claims.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        with (d / "07_qa" / "claims_verdicts.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["id", "chapter", "sentence", "verdict", "source", "note"])
            w.writeheader()
            for r in rows:
                hedge = any(x in r["sentence"] for x in finds)
                verdict = "needs-hedge" if hedge else ("source-faithful" if "[^" in r["sentence"] else "externally-verified")
                w.writerow({"id": r["id"], "chapter": r["chapter"], "sentence": r["sentence"],
                            "verdict": verdict, "source": "00_input/notes.md", "note": ""})
        cp("07_qa/patches.json", d)
    elif name == "asset-builder":
        cp(f"05_assets/{item}.svg", d)
    elif name == "cover-sales":
        if item != "thumb-check":
            for r in ("08_publish/cover_source/cover.svg", "08_publish/sales_page.md", "08_publish/pricing.md"):
                cp(r, d)
        else:
            (d / "08_publish" / "cover_source" / "thumb_check.json").write_text(
                json.dumps({"legible": True, "notes": "simulated: title and author readable"}), encoding="utf-8")
    elif name == "repair":
        rep = json.loads((d / "07_qa" / "validation.json").read_text(encoding="utf-8"))
        for f in {f for x in rep["blocking_failures"] for f in x["files"]}:
            p = d / f
            if p.suffix == ".md" and p.parent.name == "04_edited":
                p.write_text(p.read_text(encoding="utf-8").replace(" TODO", ""), encoding="utf-8")
    else:
        raise ValueError(name)


CONTRACT = {"00_intake": "intake", "01_architect": "outline", "04_structural": "directives",
            "07_fact_audit": "audit", "13_cover_sales": "cover"}


def run_stage(slug: str, nxt: dict, crash_in: str | None, log: list) -> None:
    stage, kind, run = nxt["stage"], nxt["kind"], nxt["run"]
    state.mark(slug, stage, "running")
    log.append(stage)
    if crash_in == stage:
        if kind == "parallel":  # half the items land on disk before the "kill"
            _, pending = state.pending_items(slug, stage)
            for it in pending[: max(1, len(pending) // 2)]:
                agent(run, slug, it)
        raise Crash(stage)
    if kind == "parallel":
        _, pending = state.pending_items(slug, stage)
        for it in pending:
            agent(run, slug, it)
        res = state.refresh_parallel(slug, stage)
        if res["pending"]:
            raise RuntimeError(f"{stage} left items pending: {res['pending']}")
        state.mark(slug, stage, "done", tokens=SIM_TOKENS * max(len(pending), 1), tokens_estimated=True)
        return
    if kind == "agent":
        agent(run, slug)
        if stage == "13_cover_sales":
            script("render_cover.py", slug)
            agent(run, slug, "thumb-check")
        script("check.py", slug, CONTRACT[stage])
    elif stage == "12_validate":
        while True:
            try:
                script("validate.py", slug)
                break
            except RuntimeError:
                att = state.repair_attempt(slug, stage)
                if not att["allowed"]:
                    script("gate.py", slug, "--repair")
                    raise Crash("repair-cap")
                agent("repair", slug)
                for s in ("assemble.py", "build.py"):
                    script(s, slug)
    else:
        script(run, slug)
    if kind == "agent":
        state.mark(slug, stage, "done", tokens=SIM_TOKENS, tokens_estimated=True)
    else:
        state.mark(slug, stage, "done")


def drive(slug: str, approve: bool = False, crash_in: str | None = None) -> dict:
    """Run until a gate, completion or simulated crash. Returns {'stopped': ..., 'ran': [...]}."""
    script("check.py", slug, "book")
    if approve:
        state.approve(slug)
    ran: list[str] = []
    while True:
        nxt = state.next_stage(slug)
        if nxt["action"] == "complete":
            return {"stopped": "complete", "ran": ran}
        if nxt["action"] == "gate":
            script("gate.py", slug)
            return {"stopped": nxt["gate"], "ran": ran}
        if nxt["status"] == "blocked":
            return {"stopped": "blocked", "ran": ran}
        try:
            run_stage(slug, nxt, crash_in, ran)
        except Crash as e:
            return {"stopped": f"crash:{e}", "ran": ran}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--slug", required=True)
    p.add_argument("--approve", action="store_true")
    a = p.parse_args()
    if not (book_dir(a.slug) / "state.json").exists():
        script("init_book.py", a.slug, "--fixture", "tiny-book")
        # the fixture's book.yaml carries word targets that match its chapters
    out = drive(a.slug, a.approve)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
