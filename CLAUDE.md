# BookForge: project instructions

BookForge is a book production pipeline, not a book. It turns source material in
`books/<slug>/00_input/` plus a ~15-line `book.yaml` into a PDF + EPUB bundle and Gumroad
sales copy. The full requirements are in `BOOKFORGE_BUILD_SPEC.md`.

## Philosophy: a pipeline with gates, not a chat swarm

- Every stage reads files, writes files, and exits. Agents never talk to each other; all
  hand-offs are files on disk. `/make-book <slug>` (`.claude/commands/make-book.md`) is the
  only orchestrator.
- Three human gates (sources, outline/style, final read) stop the run and write
  `07_qa/GATE.md`. Nothing passes a gate without `/make-book <slug> approve`.
- All pipeline state lives in `books/<slug>/state.json`, changed only through
  `scripts/state.py`. Re-running resumes; it never restarts completed work.
- Fail loudly and early: contract checks (`scripts/check.py`) after each agent stage,
  `scripts/validate.py` before cover/sales, repair capped at two attempts.

## Rules

- **Agents never read the full manuscript.** Whole-book reasoning (structural edit,
  cover/sales) goes through `03_draft/digest_bundle.json`. A chapter writer sees only its
  own brief; a line editor sees only its own chapter. Any stage that loads all chapters
  into one context is a bug.
- **Deterministic work belongs in `scripts/`, judgment in `.claude/agents/`.** Assembly,
  building, validation, claim extraction, duplicate detection, word counts, link checks,
  prompt construction and gate files are Python. Never add an agent that only reviews
  another agent's prose; write a validator check instead.
- **Prompts come from `scripts/prompt.py`**, passed verbatim. book.yaml, style.md and
  glossary.md form a byte-identical prefix for prompt caching: never template or reorder
  them per chapter.
- **Never hand-edit files in `06_build/` or `08_publish/`.** Re-run the stage
  (`python scripts/state.py --slug S reset --from <stage>` then `/make-book S`).
- **Never edit a completed stage's outputs to fix a downstream problem.** Fix upstream
  (brief, style, template, script) and re-run from there. The one exception is the
  user editing `outline.json`, briefs, `style.md` or `glossary.md` while gate 2 is open.
- **Adding a stage means four things:** a schema (`schemas/`), a script or agent, a
  validator or contract check, and a state entry (`STAGES`/`STAGE_INFO` in
  `scripts/state.py`, plus `make-book.md`). Ask before changing the stage order, adding
  an agent, or adding a dependency beyond pyyaml, jsonschema, pypdf, textstat, jinja2
  (and pytest for tests).
- **Books are versioned by re-running the pipeline on an updated `book.yaml`** (bump
  `version`), not by patching outputs.
- Gumroad upload stays manual. No web UI, database, KDP/ISBN/CMYK work, or batch runner.

## Quality KPIs

- Ten KPIs ([KPIS.md](KPIS.md)) define "good enough to ship". Each has a floor and a target;
  all thresholds are constants in `scripts/lib/metrics.py`. Keep it at ten: a new
  measurement either rolls up into an existing KPI or replaces one.
- Every agent stage must record its token count (`state.py mark ... --tokens N`); the
  state machine refuses to close an agent stage without one.
- Never weaken a floor to get a book through. Fix upstream (style.md, briefs, outline)
  and re-run. The cost floor's only override is `package.py --accept-over-budget`, run by
  the user.

## Documentation

- `docs/` has one folder per agent (overview, process, inputs-outputs), plus pages for
  each script, command and shared process. When you change an agent, script or stage,
  update its page in the same change.

## Working on the code

- Tests: `python -m pytest tests/` (about 3 minutes; tool-dependent tests skip without
  Typst/Pandoc/Java). `tests/smoke_run.py` drives the whole pipeline with fixture outputs
  standing in for agents: use it to check gate/resume/repair behaviour without LLM cost.
- Scripts take `--slug`, write only under `books/<slug>/`, exit non-zero with one stderr
  line. `BOOKFORGE_BOOKS_DIR` redirects the books folder (tests use a temp dir).
- External tools are located by `scripts/lib/common.py:find_tool` (PATH, then common
  Windows install paths, or `BOOKFORGE_TYPST` / `BOOKFORGE_PANDOC` / `BOOKFORGE_JAVA`).
  epubcheck is downloaded once into `.cache/`.
