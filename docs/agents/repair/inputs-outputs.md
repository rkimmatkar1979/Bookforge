# repair: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | `book.yaml` |
| prompt tail | Blocking failures (JSON) and the allowed file list |
| `07_qa/validation.json` | Full report |
| The allowed files | Normally one or two chapters in `04_edited/` |
| `01_spec/style.md` | If a fix touches prose |

## Writes

| Path | What |
|---|---|
| Files in the allowed list | In-place minimal edits |
| `logs/repair.log` | One line per file: check, what changed, or the out-of-scope diagnosis |

## Limits

- At most 2 attempts per stage (`state.json` → `repair_attempts`).
- After the cap: `07_qa/GATE.md` lists the remaining failures; you fix upstream and
  `python scripts/state.py --slug S reset --from 10_assemble` (or earlier).
