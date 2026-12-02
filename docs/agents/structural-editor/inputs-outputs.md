# structural-editor: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | `book.yaml` |
| `02_outline/outline.json` | Plan: theses, takeaways, targets, `must_not_repeat` |
| `03_draft/digest_bundle.json` | All chapter digests (≤ 6,000 tokens) |

Zero chapters of prose.

## Writes

| Path | Format |
|---|---|
| `04_edited/directives.json` | Array valid against `schemas/directives.schema.json` |
| `logs/04_structural.log` | One line: directive counts by kind and severity |

## directives.json

```json
[
  {"chapter": 3, "kind": "redundancy", "severity": "low",
   "instruction": "Chapter 3's 'Checking the page' section restates Chapter 1's memory argument; keep only the cross-reference link to Chapter 1 and one sentence."}
]
```

`kind` is one of `redundancy`, `unpaid-promise`, `underweight`, `overweight`,
`transition`, `terminology`, `ordering`. `severity` is `low`, `medium` or `high`.
`instruction` is at least 20 characters.

## Contract check

`python scripts/check.py --slug <slug> directives`
