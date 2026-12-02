# extract_claims.py (stage 06_claims)

**Does.** Finds checkable claims in the edited chapters and writes
`07_qa/claims.csv` (`id,chapter,sentence,kind`) for the fact auditor.

## Process

1. For each `04_edited/NN-*.md`, take prose paragraphs (skip headings, figures, code,
   footnote definitions, tables).
2. Split into sentences, keeping a trailing `[^n]` marker with its sentence.
3. Tag each sentence with signals: `number`, `date`, `entity` (multi-word names,
   acronyms), `citation` (`[^n]`, "study", "according to"…), `superlative`, `causal`,
   and `forbidden` (touches a `forbidden_claims` topic).
4. Keep a sentence if it has a strong signal (citation, date, entity, forbidden) or two
   weak ones. It is greedy by design: the auditor marks non-claims `not-a-claim`.
5. Write rows with verbatim sentences (whitespace collapsed) so the auditor's patch
   `find` strings match.

KPI 7 checks extraction density (≥ 3 claims per 1,000 words) to make sure this step
isn't silently missing claims.

```
python scripts/extract_claims.py --slug S
```
