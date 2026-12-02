# chapter-writer: process

## Before (orchestrator)

1. Gate 2 has been approved.
2. `state.py pending --stage 02_draft` lists chapters with no valid draft and digest on
   disk. Chapters already done are skipped, which is how crashes resume.
3. For each pending chapter, `prompt.py --agent chapter-writer --item N` builds the prompt:
   the shared prefix (book.yaml, style.md, glossary.md, chapter titles), then this
   chapter's outline entry and brief.
4. **All** pending chapters are dispatched as Tasks in a single message (parallel).

## Inside the agent

1. Read the source excerpts its brief names, only those pages.
2. Write the chapter to `words_target` ±10%, following the brief's section plan.
3. Obey `style.md` fully, including every banned pattern; use glossary terms exactly.
4. Use semantic Markdown only: `# title`, `##` sections, `> ` callouts, figure lines,
   `[^n]` footnotes, `[Chapter N](#ch-NN)` links.
5. Cite factual claims with footnotes, or phrase them as the author's view. Never invent
   statistics, studies, quotes or names; write around gaps and list them in `unresolved`.
6. Write the digest (300 words max) and a log line.

## After (orchestrator)

1. `state.py pending --stage 02_draft` again. Still-pending chapters are re-dispatched
   once, in one batch; any left after that mark the stage `failed`.
2. Tokens for the batch are recorded (`--status partial --tokens N`), then the stage is
   marked `done` with the rest.

## When it goes wrong

| Symptom | Fix |
|---|---|
| Chapter much shorter than target | KPI 2 flags it at validation; strengthen the brief and reset from `02_draft` |
| Digest over 300 words | `digest_bundle.py` fails and names it; re-run that chapter |
| Chapter repeats another's material | The structural editor should catch it as a `redundancy` directive |
