# repair: process

## Before (orchestrator)

1. `validate.py` exits non-zero.
2. `state.py repair --stage 12_validate` counts the attempt. Exit code 3 (cap of 2
   reached) → `gate.py --repair`, and the pipeline stops.
3. `prompt.py --agent repair --item 12_validate` builds the prompt: the blocking failures
   and the files the report lists for them.

## Inside the agent

Fix by check, editing only the allowed files:

| Failing check | Fix |
|---|---|
| `placeholders` | Replace `TODO` / `TKTK` / `[insert …]` / `{{` with finished text, or delete the sentence |
| `footnotes` | Give an orphan reference its definition, or remove the marker; drop unreferenced definitions |
| `links` | Point dangling `#ch-NN` links at a real chapter; remove a missing figure's line and any sentence referring to it |
| `duplicates`, `paragraph_repeats` | Cut the repeated passage in the later chapter to a one-line cross-reference |
| `claims` | Remove or hedge the named sentence, keeping grammar |
| `wordcount` | Trim padding if over; if under, log that the chapter is underweight and stop |
| `epubcheck`, `pdf` | Usually a template or build issue: log a diagnosis and stop |

Bash is for read-only inspection only. It appends one log line per file.

## After (orchestrator)

1. `assemble.py` → `build.py` → `validate.py` again.
2. Pass → `12_validate` is done. Fail → back to step 2 of "Before".
