# render_cover.py (inside stage 13_cover_sales)

**Does.** Renders the layered `08_publish/cover_source/cover.svg` to PNGs with Typst.

| Output | Size | Used for |
|---|---|---|
| `08_publish/cover.png` | 1600×2560 | Gumroad product image, EPUB cover |
| `08_publish/cover@2x.png` | 3200×5120 | Retina |
| `08_publish/cover-thumb-150.png` | 150×240 | Legibility check: cover-sales reads it back |

## Process

1. Warn if the SVG has no `<g id="layer-…">` groups.
2. Compile a 5 × 8 in Typst page holding the SVG at 320, 640 and 30 ppi.
3. Read each PNG's header and fail unless the size is exact.

```
python scripts/render_cover.py --slug S
```
