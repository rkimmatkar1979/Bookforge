# architect: process

## Before (orchestrator)

1. Gate 1 has been approved (`/make-book S approve`).
2. `prompt.py --agent architect` builds the prompt: `book.yaml` prefix, paths to the
   intake reports, and the style template `templates/style.md.example`.
3. One Task is dispatched with `subagent_type: architect`.

## Inside the agent

1. Read the source index, gap list and positioning. Read specific source pages only
   when the index isn't enough.
2. Break the promise into 2–6 `promise_parts` (`p1`, `p2`, …), worded with terms the
   chapters will actually use.
3. Plan exactly `chapters` chapters in reading order. For each: slug, title, a thesis
   that could be argued with, a concrete takeaway, a word target, the promise parts it
   `serves`, source anchors, figures, `must_not_repeat`, `pays_off_promise`.
4. Make word targets sum to `words_total` ±5%, with no chapter below 60% of the mean.
5. Number figures `fig-01`… across the book; each `desc` is a full drawing spec.
6. Write one 25–50 line brief per chapter: section plan, sources, figure references,
   what neighbouring chapters cover, how to open and hand off, claim limits.
7. Write `style.md` from the template: voice, rhythm (sentence-length spread ≥ 8 words,
   varied paragraphs and openers), mechanics, and the Banned patterns list in its
   machine-read format.
8. Write `glossary.md`: every term of art, one line each, with the chapter introducing it.

## After (orchestrator)

1. `check.py --slug S outline` verifies: schema, chapter count, word sum ±5%, unique
   slugs and figure ids, one brief per chapter, valid `must_not_repeat`, every promise
   part served and every chapter serving one, at least 5 parseable banned patterns,
   a non-empty glossary.
2. On failure, one retry with the error; then `failed`.
3. `state.py mark --stage 01_architect --status done --tokens N`.
4. Gate 2 opens: `gate.py` writes `GATE.md` and snapshots these files for KPI 10.

## When it goes wrong

| Symptom | Fix |
|---|---|
| Word targets don't sum to `words_total` | Edit targets at gate 2, or reset and re-run |
| A promise part is served by no chapter | Add it to a chapter's `serves` (and its brief), or reword the part |
| Chapters overlap | Tighten `must_not_repeat` and the briefs' "do not cover" lines at gate 2 |
