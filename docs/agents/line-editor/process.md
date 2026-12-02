# line-editor: process

## Before (orchestrator)

1. `04_structural` is done and `directives.json` passed its check.
2. `state.py pending --stage 05_line_edit` lists chapters with no edited file yet.
3. For each, `prompt.py --agent line-editor --item N` builds the prompt: the shared
   prefix, the draft's path, and only the directives where `chapter == N`.
4. All pending chapters are dispatched in one message (parallel).

## Inside the agent

1. Read `03_draft/NN-<slug>.md`.
2. Apply every directive. If one can't be applied without material it doesn't have,
   apply what it can and say so in the log line.
3. Line edit: cut filler, make vague sentences concrete, keep claims and citations (may
   tighten wording, never add facts, numbers or sources).
4. Voice pass: rewrite banned patterns. Break reflexive triads, turn "not just X but Y"
   into a direct statement, delete throat-clearing and paragraph-initial
   Moreover/Furthermore/Additionally, replace one-line aphorism endings, cut em-dashes.
   Vary sentence length to meet the style's spread.
5. Keep length within ±10% of the draft unless a directive says otherwise.
6. Preserve the mechanics exactly: `# title`, `##` sections, callouts, figure lines,
   footnote markers with their definitions, chapter links.
7. Write the edited chapter and a log line.

## After (orchestrator)

1. `state.py pending` again; one re-dispatch for anything missing, then `failed`.
2. Mark `done` with the stage's token total.

## When it goes wrong

| Symptom | Fix |
|---|---|
| KPI 5/6 warnings at validation | Strengthen `style.md` rhythm rules; reset from `05_line_edit` (or `02_draft`) |
| A footnote lost its definition | KPI 1 blocks; the repair agent restores it |
