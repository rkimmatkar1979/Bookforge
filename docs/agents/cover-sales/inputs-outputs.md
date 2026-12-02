# cover-sales: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | `book.yaml` (title, subtitle, pen name, tier, forbidden claims) |
| `01_spec/positioning.md` | Audience, angle |
| `03_draft/digest_bundle.json` | What each chapter delivers |
| `02_outline/outline.json` | Titles, takeaways, exhibits only |
| `08_publish/cover-thumb-150.png` | thumb-check mode only |

## Writes

| Path | Mode |
|---|---|
| `08_publish/cover_source/cover.svg` | create (and thumb-check if redrawn) |
| `08_publish/cover_source/thumb_check.json` | thumb-check |
| `08_publish/sales_page.md` | create |
| `08_publish/pricing.md` | create |
| `06_build/bonuses/*` | create, premium tier only |
| `logs/13_cover_sales.log` | one line per mode |

`cover.png`, `cover@2x.png` and `cover-thumb-150.png` are made from `cover.svg` by
[`render_cover.py`](../../scripts/render-cover.md), not by the agent.

## Contract check

`python scripts/check.py --slug <slug> cover`
