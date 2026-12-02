# fact-auditor: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | `book.yaml` (`forbidden_claims`, `citation_policy`) |
| `07_qa/claims.csv` | `id,chapter,sentence,kind`, where `sentence` is verbatim chapter text |
| `00_input/*`, `07_qa/source_index.md` | Only to check claims citing a source document |
| the web | WebSearch / WebFetch |

## Writes

| Path | Format |
|---|---|
| `07_qa/claims_verdicts.csv` | `id,chapter,sentence,verdict,source,note` |
| `07_qa/patches.json` | Array valid against `schemas/patches.schema.json` |
| `logs/07_fact_audit.log` | One line: counts per verdict, patches |

## Verdicts

| Verdict | Meaning | Patch? |
|---|---|---|
| `externally-verified` | Confirmed by an independent source (URL) | no |
| `source-faithful` | Matches a `00_input/` doc, no independent confirmation | no |
| `unverified` | Plausible, harmless as phrased, no source found | no |
| `needs-hedge` | Directionally right but overstated | yes |
| `false` | Contradicted by a reliable source | yes |
| `unverifiable-remove` | Specific-sounding, unsupported, or a forbidden topic | yes |
| `not-a-claim` | No factual content | no |

## patches.json

```json
[{"file": 1,
  "find": "Researchers who study recall have long noted that people overrate how well they will remember routine events.",
  "replace": "Studies of memory suggest that people often overrate how well they will remember routine events.",
  "reason": "needs-hedge: secondary summary, not a primary study",
  "claim_id": "c0001"}]
```

## Contract check

`python scripts/check.py --slug <slug> audit`
