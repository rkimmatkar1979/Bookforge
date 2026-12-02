# Style guide

<!-- The architect rewrites everything above "## Banned patterns" for each book.
     Keep the Banned patterns section's line format: validate.py parses it.
     Format: - `regex` (max N per 1000 words) description
     Regexes are Python syntax, matched case-insensitively against prose. -->

## Voice

- Register: plain, practical, warm. No hype.
- Person: second person ("you") for instruction; first person singular only for short author anecdotes, at most once per chapter.
- Tense: present tense for explanation; past tense only inside stories and case examples.

## Rhythm

- Sentence length: mean 14-20 words, standard deviation at least 7. Mix 4-word sentences with 30-word ones.
- Paragraphs: 2-6 sentences. No single-sentence paragraph more than once per section.
- Lists: only when the content really is a list. Default to prose.

## Mechanics

- Headings: `##` for sections, `###` sparingly. No bold-label pseudo-headings.
- Callouts: `> ` blockquote for one key idea per section at most.
- Figures: `![fig-NN](../05_assets/fig-NN.svg)` on its own line, referenced in the prose.
- Citations: `[^n]` footnotes, definitions at the end of the chapter.
- Numbers: spell out one to nine; numerals for 10 and up, percentages, and measurements.

## Banned patterns

- `\bnot (just|only|merely) [^.]{1,60}?,? but\b` (max 0 per 1000 words) "not just X but Y" construction
- `in today's (fast-paced|busy|modern|digital) world` (max 0 per 1000 words) stock opener
- `\bit'?s (important|worth|crucial) (to note|noting|to remember)\b` (max 0 per 1000 words) throat-clearing
- `^(Moreover|Furthermore|Additionally),` (max 0 per 1000 words) paragraph-initial connective
- `—` (max 3 per 1000 words) em-dash overuse
- `\b\w+, \w+,? and \w+\b` (max 4 per 1000 words) triadic list as default rhythm
- `\b(delve|tapestry|unlock|game-changer|landscape of|navigate the)\b` (max 0 per 1000 words) stock AI vocabulary
- `^[A-Z][^.!?\n]{0,40}\.$` (max 2 per 1000 words) one-line aphorism closing a section
