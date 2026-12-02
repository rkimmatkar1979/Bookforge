# intake: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | `book.yaml` (title, audience, promise, forbidden claims) |
| `books/<slug>/00_input/*` | Your PDFs, `.docx`, `.md` notes |
| URLs in `00_input/links.txt` | Fetched once each |

## Writes

| Path | Format | Size |
|---|---|---|
| `07_qa/source_index.md` | Table: Source · What it is · Authoritative for (with page anchors) | under 80 lines |
| `07_qa/gap_list.md` | `# Gap list` then a numbered list, promise-threatening gaps first | as long as honest |
| `01_spec/positioning.md` | Audience, shelf, competitors, angle | under 25 lines |
| `logs/00_intake.log` | One line: sources, gaps, how many threaten the promise | append |

## Example gap list

```markdown
# Gap list

1. The memory claim (p2) has no primary study. Chapter 1 must hedge it or a source must be added.
2. No material on digital notebooks beyond a one-line mention.
```

## Contract check

`python scripts/check.py --slug <slug> intake`: all three files exist and are non-empty.
