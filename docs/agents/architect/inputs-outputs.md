# architect: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | `book.yaml` |
| `07_qa/source_index.md`, `07_qa/gap_list.md`, `01_spec/positioning.md` | Intake's reports |
| `templates/style.md.example` | The style-guide format, including the banned-pattern line syntax |
| `00_input/...` (specific pages only) | When the index isn't enough |

## Writes

| Path | Format |
|---|---|
| `02_outline/outline.json` | Valid against `schemas/outline.schema.json` |
| `02_outline/briefs/NN.md` | One per chapter, 25–50 lines |
| `01_spec/style.md` | Voice, rhythm, mechanics, `## Banned patterns` |
| `01_spec/glossary.md` | `- **term**: definition (chapter N)` |
| `logs/01_architect.log` | One line: chapters, total words, figures |

## outline.json (trimmed)

```json
{
  "promise_parts": [{"id": "p1", "text": "a weekly notebook routine for the garden"}],
  "chapters": [{
    "n": 2, "slug": "the-weekly-page", "title": "The Weekly Page",
    "thesis": "...", "takeaway": "...", "words_target": 700,
    "serves": ["p1"], "sources": ["00_input/notes.md#p3"],
    "exhibits": [{"id": "fig-01", "kind": "diagram", "desc": "..."}],
    "must_not_repeat": [1], "pays_off_promise": true
  }],
  "arc": "...", "front_matter": ["half-title", "title", "copyright", "toc"],
  "back_matter": ["notes", "further-reading", "about-author", "also-by"]
}
```

## Banned-pattern line format (machine-read by validate.py)

```
- `\bnot (just|only|merely) [^.]{1,60}?,? but\b` (max 0 per 1000 words) "not just X but Y"
```

## Contract check

`python scripts/check.py --slug <slug> outline`
