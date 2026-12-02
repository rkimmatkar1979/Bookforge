# Gates

A gate is a point where the pipeline stops and waits for you. Nothing passes a gate
without `/make-book <slug> approve`, even if you said "go ahead" earlier.

## The three gates

| Gate | Opens after | You look at | You decide |
|---|---|---|---|
| 1 `sources_approved` | 00 intake | `07_qa/gap_list.md`, `source_index.md`, `01_spec/positioning.md` | Proceed, add sources, or narrow the promise |
| 2 `outline_approved` | 01 architect | `02_outline/outline.json`, `briefs/`, `01_spec/style.md`, `glossary.md` | Approve, or edit those files first. **The highest-leverage decision** |
| 3 `final_read` | 13 cover-sales | `06_build/book.pdf` end to end, `book.epub`, cover, thumbnail, sales page, pricing, KPI scorecard | Approve to package, or fix upstream and reset |

## What happens at a gate (process)

1. `state.py next` reports `{"action": "gate", ...}`.
2. The orchestrator runs `python scripts/gate.py --slug <slug>`, which:
   1. writes `07_qa/GATE.md` (under 30 lines): which gate, files to read, decisions,
      flagged items, the resume command;
   2. marks the next stage `blocked` in `state.json`;
   3. snapshots the files you may edit at this gate (for KPI 10, the human edit rate).
3. The orchestrator prints the gate and **stops the turn**.
4. You read, edit if you want, then run `/make-book <slug> approve`.
5. `state.py approve` records the approval, unblocks the stage, measures your edits
   against the snapshot, and renames `GATE.md` to `GATE.<gate>.approved.md`.

## Changing your mind at a gate

| You want to | Run |
|---|---|
| Add sources (gate 1) | drop files in `00_input/`, then `python scripts/state.py --slug <slug> reset --from 00_intake` |
| Regenerate the outline (gate 2) | `python scripts/state.py --slug <slug> reset --from 01_architect` |
| Redo cover and sales only (gate 3) | `python scripts/state.py --slug <slug> reset --from 13_cover_sales` |
| Fix a text problem (gate 3) | fix upstream (brief or style), then `reset --from` the right stage |

A reset also closes any later gates again, so nothing slips through unreviewed.

## The repair-cap gate

If validation still fails after two repair attempts, `gate.py --repair` writes a
`GATE.md` listing the failures and marks `12_validate` blocked. Fix the cause upstream,
then `reset --from 10_assemble` (or earlier).
