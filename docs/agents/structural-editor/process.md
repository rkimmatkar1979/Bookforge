# structural-editor: process

## Before (orchestrator)

1. `03_digest` is done: `digest_bundle.py` has written `03_draft/digest_bundle.json`.
2. `prompt.py --agent structural-editor` builds the prompt: `book.yaml` prefix plus the
   two paths it may read.
3. One Task is dispatched.

## Inside the agent

1. Read `outline.json` and `digest_bundle.json`, nothing else.
2. Compare digests against the outline and against each other, looking for:
   - `redundancy`: the same idea or example in two chapters (overlapping terms or claims,
     `must_not_repeat` broken);
   - `unpaid-promise`: a `pays_off_promise` chapter whose takeaway doesn't deliver, or
     `unresolved` items that matter;
   - `underweight` / `overweight`: words far from target, or a takeaway too thin or broad;
   - `transition`: a closing sentence that doesn't hand off to the next opening;
   - `terminology`: a term used before its chapter introduces it, or two names for one idea;
   - `ordering`: a chapter depending on something introduced later.
3. Write a directive only when it changes the book. Each must be applicable by someone
   who sees only that one chapter: name the other chapter, the concept and the action.
   Zero directives is valid for a sound draft.

## After (orchestrator)

1. `check.py --slug S directives` validates the schema and chapter numbers, writes
   `logs/04_structural.counts.log`, and warns on zero directives for 3+ chapters.
2. One retry on failure, then `failed`.
3. `state.py mark --stage 04_structural --status done --tokens N`.

## Good vs bad directive

- Good: "Chapter 7 re-explains the activation-cost framework introduced in Chapter 3;
  cut to a one-line cross-reference `[Chapter 3](#ch-03)` and proceed to the worked example."
- Bad: "Tighten chapter 7." / "Make it flow better."
