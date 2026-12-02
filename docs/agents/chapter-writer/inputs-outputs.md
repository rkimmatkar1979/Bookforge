# chapter-writer: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | book.yaml, style.md, glossary.md, chapter title list |
| prompt tail | its own outline entry and brief (`02_outline/briefs/NN.md`) |
| `00_input/...#pN-M` | Only the source pages the brief names |

## Writes

| Path | Format |
|---|---|
| `03_draft/NN-<slug>.md` | Semantic Markdown chapter |
| `03_draft/digests/NN.json` | Valid against `schemas/digest.schema.json`, max 300 words |
| `logs/02_draft.NN.log` | One line: chapter, words, unresolved count |

## Chapter Markdown rules

```markdown
# The Weekly Page

## One spread per week

Text with a citation.[^1]

> One callout per section at most.

![fig-01](../05_assets/fig-01.svg)

See [Chapter 1](#ch-01).

[^1]: Source, page.
```

Not allowed: inline HTML, raw LaTeX/Typst, bold-label pseudo-headings (`**Tip:**`),
placeholders (`TODO`, `TKTK`, `[insert`, `{{`).

## Digest

```json
{"n": 2, "words": 680, "thesis": "...", "takeaway": "...",
 "terms_introduced": ["spread"], "terms_used": ["garden notebook"],
 "claims": ["Early sowings germinated at about half the rate (notes p3)"],
 "opening_sentence": "verbatim", "closing_sentence": "verbatim", "unresolved": []}
```

## Checked by

`state.py pending` (draft exists, digest is schema-valid) and `digest_bundle.py`
(300-word cap, 6,000-token bundle cap).
