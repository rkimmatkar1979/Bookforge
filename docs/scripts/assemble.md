# assemble.py (stage 10_assemble)

**Does.** Builds `06_build/manuscript.md` from front matter, the edited chapters in
outline order, and back matter.

## Process

1. Render `templates/front_matter.md.j2` with book.yaml: YAML metadata, half-title and
   title pages (Typst blocks), copyright, contents, page-number reset.
2. For each outline chapter, read `04_edited/NN-<slug>.md` (fail if missing) and:
   - give its heading a stable id: `# Title {#ch-NN}` (cross-reference target);
   - namespace footnotes per chapter: `[^1]` in chapter 3 → `[^c03-1]`;
   - point figures at `../05_assets/fig-NN.svg`, caption them from the exhibit `desc`,
     and add `{#fig-NN}`.
3. Render `templates/back_matter.md.j2`: further reading, about the author, also by.
   Sections appear only when book.yaml supplies their content.
4. Write the manuscript.

Never hand-edit `06_build/manuscript.md`: fix the chapter or template and re-run.

```
python scripts/assemble.py --slug S
```
