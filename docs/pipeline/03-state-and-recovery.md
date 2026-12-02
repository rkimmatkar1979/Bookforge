# State and recovery

Everything the pipeline knows about a book lives in `books/<slug>/state.json`. Only
`scripts/state.py` changes it, behind a file lock, and every write is checked against
`schemas/state.schema.json`.

## What state.json holds

```json
{
  "slug": "habit-systems",
  "stages": {
    "00_intake":   {"status": "done", "at": "...", "tokens": 18420},
    "02_draft":    {"status": "partial", "done": [1, 2, 3], "pending": [4, 5], "tokens": 61000},
    "...":         {"status": "pending"}
  },
  "gates": {"sources_approved": true, "outline_approved": true, "final_read": false},
  "repair_attempts": {"12_validate": 1}
}
```

Statuses: `pending`, `running`, `partial`, `done`, `failed`, `blocked`.

## Resuming (process)

1. `/make-book <slug>` asks `state.py next` for the first stage that isn't `done`.
2. A stage left `running` (the process was killed) is simply run again.
3. Parallel stages (`02_draft`, `05_line_edit`, `09_figures`) work out progress from
   disk: `state.py pending --stage X` lists items whose output files are missing.
   Finished chapters or figures are never redone.
4. A `done` stage is never recomputed unless you reset it.

## Token accounting (mandatory)

An agent or parallel stage cannot be marked `done` without a token count:

```
python scripts/state.py --slug S mark --stage 02_draft --status done --tokens 61000
```

Add `--estimated` if any Task result didn't report its total; the status view then
shows `~`. Parallel stages also record tokens per batch (`--status partial --tokens N`),
so a crash loses nothing. These numbers feed KPI 9 (cost per book).

## Repair loop

When `validate.py` fails a blocking floor:

1. `state.py repair --stage 12_validate` counts the attempt (exit 3 once 2 are used).
2. The `repair` agent fixes only the files the report names.
3. `assemble.py` and `build.py` run again, then `validate.py`.
4. After two failed attempts: `gate.py --repair` and the pipeline stops.

## Useful commands

| Command | Does |
|---|---|
| `python scripts/state.py --slug S status` | Table of every stage, gate, tokens, next step |
| `python scripts/state.py --slug S next` | JSON: what the orchestrator should do now |
| `python scripts/state.py --slug S reset --from STAGE` | Force STAGE and everything after back to pending |
| `python scripts/state.py --slug S approve` | Approve the waiting gate (what `/make-book S approve` does) |
