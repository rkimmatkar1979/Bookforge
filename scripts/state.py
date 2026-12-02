#!/usr/bin/env python3
"""Pipeline state: read/write/lock books/<slug>/state.json.

Library helpers: load(), save(), mark(), next_stage(), is_done().
CLI (all print JSON on stdout unless noted):
  state.py --slug S next                       what the orchestrator should do now
  state.py --slug S mark --stage X --status Y  [--tokens N] [--note TEXT]
  state.py --slug S pending --stage X          recompute done/pending items from disk
  state.py --slug S approve                    approve the gate that is currently blocking
  state.py --slug S reset --from X             force X and every later stage back to pending
  state.py --slug S repair --stage X           count a repair attempt; exit 3 when the cap is hit
  state.py --slug S check                      validate book.yaml and state.json
  state.py --slug S status                     human-readable table
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import (  # noqa: E402
    BookForgeError, base_parser, book_dir, chapter_files, load_book, load_json,
    load_outline, require_book, run_main, schema_errors, write_json,
)

STAGES = [
    "00_intake", "01_architect", "02_draft", "03_digest", "04_structural",
    "05_line_edit", "06_claims", "07_fact_audit", "08_patch", "09_figures",
    "10_assemble", "11_build", "12_validate", "13_cover_sales", "14_package",
]

# kind: agent | parallel | script.  run: agent name or script command.
STAGE_INFO = {
    "00_intake":      {"kind": "agent", "run": "intake"},
    "01_architect":   {"kind": "agent", "run": "architect"},
    "02_draft":       {"kind": "parallel", "run": "chapter-writer"},
    "03_digest":      {"kind": "script", "run": "digest_bundle.py"},
    "04_structural":  {"kind": "agent", "run": "structural-editor"},
    "05_line_edit":   {"kind": "parallel", "run": "line-editor"},
    "06_claims":      {"kind": "script", "run": "extract_claims.py"},
    "07_fact_audit":  {"kind": "agent", "run": "fact-auditor"},
    "08_patch":       {"kind": "script", "run": "apply_patches.py"},
    "09_figures":     {"kind": "parallel", "run": "asset-builder"},
    "10_assemble":    {"kind": "script", "run": "assemble.py"},
    "11_build":       {"kind": "script", "run": "build.py"},
    "12_validate":    {"kind": "script", "run": "validate.py"},
    "13_cover_sales": {"kind": "agent", "run": "cover-sales"},
    "14_package":     {"kind": "script", "run": "package.py"},
}

# A gate must be approved before the named stage may start.
GATE_BEFORE = {
    "01_architect": "sources_approved",
    "02_draft": "outline_approved",
    "14_package": "final_read",
}
GATES = list(GATE_BEFORE.values())
REPAIR_CAP = 2
STATUSES = {"pending", "running", "partial", "done", "failed", "blocked"}


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def state_path(slug: str) -> Path:
    return book_dir(slug) / "state.json"


def initial_state(slug: str) -> dict:
    return {
        "slug": slug,
        "stages": {s: {"status": "pending"} for s in STAGES},
        "gates": {g: False for g in GATES},
        "repair_attempts": {},
    }


@contextmanager
def lock(slug: str, timeout: float = 10.0):
    """Exclusive lock via O_EXCL lockfile. Stale locks (>60s) are broken."""
    path = book_dir(slug) / "state.json.lock"
    start = time.time()
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > 60:
                    path.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.time() - start > timeout:
                raise BookForgeError(f"state.json is locked by another process ({path})")
            time.sleep(0.05)
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def load(slug: str) -> dict:
    path = state_path(slug)
    if not path.exists():
        raise BookForgeError(f"no state.json for '{slug}'; run scripts/init_book.py --slug {slug}")
    st = load_json(path)
    errs = schema_errors(st, "state.schema.json")
    if errs:
        raise BookForgeError("state.json invalid: " + "; ".join(errs))
    # forward-compatible: add any stage/gate introduced after the job was created
    for s in STAGES:
        st["stages"].setdefault(s, {"status": "pending"})
    for g in GATES:
        st["gates"].setdefault(g, False)
    return st


def save(slug: str, st: dict) -> None:
    errs = schema_errors(st, "state.schema.json")
    if errs:
        raise BookForgeError("refusing to write invalid state.json: " + "; ".join(errs))
    write_json(state_path(slug), st)


def _update(slug: str, fn):
    with lock(slug):
        st = load(slug)
        result = fn(st)
        save(slug, st)
    return result


def mark(slug: str, stage: str, status: str, **extra) -> dict:
    if stage not in STAGES:
        raise BookForgeError(f"unknown stage '{stage}'")
    if status not in STATUSES:
        raise BookForgeError(f"unknown status '{status}'")

    def fn(st):
        entry = st["stages"][stage]
        entry["status"] = status
        entry["at"] = now()
        if status == "done":
            entry.pop("pending", None)
            entry.pop("gate", None)
        for k, v in extra.items():
            if v is None:
                continue
            if k == "tokens":
                entry["tokens"] = int(entry.get("tokens", 0)) + int(v)
            elif k == "tokens_estimated":
                entry["tokens_estimated"] = bool(entry.get("tokens_estimated")) or bool(v)
            else:
                entry[k] = v
        # Token accounting is mandatory: an LLM stage cannot be closed without a count.
        if status == "done" and STAGE_INFO[stage]["kind"] != "script" and not entry.get("tokens"):
            if not (STAGE_INFO[stage]["kind"] == "parallel" and _no_work_items(slug, stage)):
                raise BookForgeError(
                    f"{stage} is an agent stage: mark it done with --tokens N "
                    "(sum of the Task results' token totals; add --estimated if any were not reported)")
        return entry

    return _update(slug, fn)


def _no_work_items(slug: str, stage: str) -> bool:
    done, pending = pending_items(slug, stage)
    return not done and not pending


def is_done(slug: str, stage: str) -> bool:
    return load(slug)["stages"][stage]["status"] == "done"


def next_stage(slug: str, st: dict | None = None) -> dict:
    st = st or load(slug)
    for stage in STAGES:
        gate = GATE_BEFORE.get(stage)
        if gate and not st["gates"][gate]:
            return {"action": "gate", "gate": gate, "before": stage}
        status = st["stages"][stage]["status"]
        if status != "done":
            info = STAGE_INFO[stage]
            return {"action": "run", "stage": stage, "status": status, **info}
    return {"action": "complete"}


# ---------------------------------------------------------------- disk-derived progress

def pending_items(slug: str, stage: str) -> tuple[list, list]:
    """Work items for a parallel stage, split into (done, pending) by what exists on disk."""
    d = require_book(slug)
    outline = load_outline(slug)
    chapters = [c for c in outline["chapters"]]
    done, pending = [], []
    if stage == "02_draft":
        for c in chapters:
            md = d / "03_draft" / f"{c['n']:02d}-{c['slug']}.md"
            dg = d / "03_draft" / "digests" / f"{c['n']:02d}.json"
            ok = md.exists() and md.stat().st_size > 0 and dg.exists()
            if ok:
                try:
                    ok = not schema_errors(json.loads(dg.read_text(encoding="utf-8")), "digest.schema.json")
                except json.JSONDecodeError:
                    ok = False
            (done if ok else pending).append(c["n"])
    elif stage == "05_line_edit":
        for c in chapters:
            md = d / "04_edited" / f"{c['n']:02d}-{c['slug']}.md"
            (done if md.exists() and md.stat().st_size > 0 else pending).append(c["n"])
    elif stage == "09_figures":
        for c in chapters:
            for ex in c["exhibits"]:
                f = d / "05_assets" / f"{ex['id']}.svg"
                (done if f.exists() and f.stat().st_size > 0 else pending).append(ex["id"])
    else:
        raise BookForgeError(f"stage '{stage}' is not a parallel stage")
    return done, pending


def refresh_parallel(slug: str, stage: str) -> dict:
    """Record disk progress. Never closes the stage: the orchestrator marks it done
    with the stage's token total once nothing is pending."""
    done, pending = pending_items(slug, stage)
    status = "partial" if done else "pending"
    entry = mark(slug, stage, status, done=done, pending=pending)
    return {"stage": stage, "status": entry["status"], "done": done, "pending": pending}


# ---------------------------------------------------------------- gates / repair / reset

def approve(slug: str) -> dict:
    def fn(st):
        nxt = next_stage(slug, st)
        if nxt["action"] != "gate":
            raise BookForgeError("no gate is waiting for approval")
        st["gates"][nxt["gate"]] = True
        entry = st["stages"][nxt["before"]]
        if entry["status"] == "blocked":
            entry["status"] = "pending"
            entry.pop("gate", None)
            entry["at"] = now()
        return nxt["gate"]

    gate = _update(slug, fn)
    import human_edits

    human_edits.measure(slug, gate, "approve")
    gate_md = book_dir(slug) / "07_qa" / "GATE.md"
    if gate_md.exists():
        gate_md.replace(gate_md.with_name(f"GATE.{gate}.approved.md"))
    return {"approved": gate}


def reset(slug: str, from_stage: str) -> dict:
    if from_stage not in STAGES:
        raise BookForgeError(f"unknown stage '{from_stage}'")
    idx = STAGES.index(from_stage)
    import human_edits

    for e in load(slug)["stages"].values():   # edits made while a gate was open count too
        if e.get("status") == "blocked" and e.get("gate") in GATES:
            human_edits.measure(slug, e["gate"], f"reset-from-{from_stage}")

    def fn(st):
        for s in STAGES[idx:]:
            st["stages"][s] = {"status": "pending", "at": now()}
            st["repair_attempts"].pop(s, None)
        for stage, gate in GATE_BEFORE.items():
            if STAGES.index(stage) > idx:
                st["gates"][gate] = False
        return STAGES[idx:]

    return {"reset": _update(slug, fn)}


def repair_attempt(slug: str, stage: str) -> dict:
    def fn(st):
        n = st["repair_attempts"].get(stage, 0)
        if n >= REPAIR_CAP:
            return {"stage": stage, "attempt": n, "allowed": False}
        st["repair_attempts"][stage] = n + 1
        return {"stage": stage, "attempt": n + 1, "allowed": True}

    return _update(slug, fn)


def status_table(slug: str) -> str:
    st = load(slug)
    lines = [f"BookForge: {slug}"]
    for s in STAGES:
        gate = GATE_BEFORE.get(s)
        if gate:
            lines.append(f"  >> gate {gate}: {'approved' if st['gates'][gate] else 'waiting'}")
        e = st["stages"][s]
        extra = ""
        if e.get("pending"):
            extra = f"  pending={e['pending']}"
        if e.get("tokens"):
            extra += f"  tokens={e['tokens']}" + ("~" if e.get("tokens_estimated") else "")
        lines.append(f"  {s:<15} {e['status']:<8}{extra}")
    total = sum(e.get("tokens", 0) for e in st["stages"].values())
    lines.append(f"  tokens total: {total}" + (" (some estimated, ~)" if any(e.get("tokens_estimated") for e in st["stages"].values()) else ""))
    if st["repair_attempts"]:
        lines.append(f"  repair attempts: {st['repair_attempts']}")
    nxt = next_stage(slug, st)
    lines.append("  next: " + (nxt.get("stage") or nxt.get("gate") or "complete"))
    return "\n".join(lines)


# ---------------------------------------------------------------- CLI

def main() -> int:
    p = base_parser("BookForge pipeline state")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("next")
    m = sub.add_parser("mark")
    m.add_argument("--stage", required=True)
    m.add_argument("--status", required=True)
    m.add_argument("--tokens", type=int, help="tokens used by this stage's agent calls (required to close an agent stage)")
    m.add_argument("--estimated", action="store_true", help="token count is an estimate, not reported usage")
    m.add_argument("--note")
    pe = sub.add_parser("pending")
    pe.add_argument("--stage", required=True)
    sub.add_parser("approve")
    r = sub.add_parser("reset")
    r.add_argument("--from", dest="from_stage", required=True)
    rp = sub.add_parser("repair")
    rp.add_argument("--stage", required=True)
    sub.add_parser("check")
    sub.add_parser("status")
    a = p.parse_args()

    if a.cmd == "next":
        out = next_stage(a.slug)
    elif a.cmd == "mark":
        out = mark(a.slug, a.stage, a.status, tokens=a.tokens, note=a.note,
                   tokens_estimated=True if a.estimated else None)
    elif a.cmd == "pending":
        out = refresh_parallel(a.slug, a.stage)
    elif a.cmd == "approve":
        out = approve(a.slug)
    elif a.cmd == "reset":
        out = reset(a.slug, a.from_stage)
    elif a.cmd == "repair":
        out = repair_attempt(a.slug, a.stage)
        print(json.dumps(out))
        if not out["allowed"]:
            print(f"error: repair cap ({REPAIR_CAP}) reached for {a.stage}; gate required", file=sys.stderr)
            return 3
        return 0
    elif a.cmd == "check":
        load_book(a.slug)
        load(a.slug)
        out = {"ok": True}
    else:
        print(status_table(a.slug))
        return 0
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    run_main(main)
