# intake: process

## Before (orchestrator)

1. `check.py --slug S book` validates `book.yaml`; missing fields are named and the run stops.
2. `state.py next` returns `00_intake`; the stage is marked `running`.
3. `prompt.py --agent intake` builds the prompt: the `book.yaml` prefix plus the list of
   files in `00_input/`. It fails if `00_input/` is empty.
4. One Task is dispatched with `subagent_type: intake`.

## Inside the agent

1. Extract text from each source with Bash (PDF via pypdf, `.docx` via its XML); fetch
   each URL in `links.txt` once with WebFetch, following no further links.
2. For every source, note what it is (type, author, date), its page or section ranges,
   and what it is authoritative for, with anchors such as `notes.pdf#p12-18`.
3. Break the `promise` into the concrete things a reader must be able to do or know.
4. For each part, find supporting material, or record a gap: what is missing and what
   kind of source would fill it. Gaps that threaten the promise go first.
5. Flag sources that are thin, dated, secondary-only, or touch a `forbidden_claims` topic.
6. Write positioning: audience, shelf, competing kinds of book, the sharpest supported angle.
7. Write the three files with Bash heredocs (it has no Write tool) and append one log line.

## After (orchestrator)

1. `check.py --slug S intake` confirms the three files exist and aren't empty.
2. On failure, the agent is dispatched once more with the error appended; a second
   failure marks the stage `failed`.
3. `state.py mark --stage 00_intake --status done --tokens N`.
4. `state.py next` now reports gate `sources_approved` → `gate.py` writes `GATE.md` and
   the run stops.

## When it goes wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| `00_input/ is empty` | No sources added | Add files, re-run `/make-book S` |
| Gap list says the promise is mostly unsupported | Sources don't match the promise | Add sources or narrow `promise` in `book.yaml`, then `reset --from 00_intake` |
| A PDF yields no text | Scanned image PDF | Provide a text PDF or OCR it first |
