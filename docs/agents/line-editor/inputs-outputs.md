# line-editor: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | book.yaml, style.md, glossary.md, chapter title list |
| prompt tail | its chapter's directives (JSON) |
| `03_draft/NN-<slug>.md` | The one draft chapter |

## Writes

| Path | Format |
|---|---|
| `04_edited/NN-<slug>.md` | Full edited chapter, same Markdown rules as the draft |
| `logs/05_line_edit.NN.log` | One line: directives applied/skipped, words before → after |

Never writes to `03_draft/`.

## Checked by

`state.py pending --stage 05_line_edit` (file exists and isn't empty), then every
validator in [`validate.py`](../../scripts/validate.md), above all KPIs 1, 4, 5 and 6.
