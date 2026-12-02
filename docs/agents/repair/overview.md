# repair: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| inside `12_validate` | Sonnet | Read, Write, Bash | only when validation fails, at most 2 times |

**What it does.** Makes the smallest edits that fix a failing validation, in exactly
the files the report names.

**Why it exists.** Most blocking failures (a stray `TODO`, an orphaned footnote, a
dangling link, a false claim left in) are small and local. Fixing them automatically
saves a full re-run, but the cap stops endless loops.

**What it never does.** Widen its scope; edit `06_build/`, `08_publish/`, `scripts/`,
`schemas/`, `templates/`, `state.json` or `validation.json`; weaken a check; draw
figures; or add substance. If the cause is outside its files, it writes a diagnosis to
the log and stops.

**Followed by.** The orchestrator re-runs assemble, build and validate. After two
failed attempts, a repair-cap gate stops the pipeline.

**KPIs it influences.** Fixes KPI 1, 2, 4 and 7 floors where the fix is local. Repair
attempts are reported under KPI 9 (target: 0).

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/repair.md`](../../../.claude/agents/repair.md)
