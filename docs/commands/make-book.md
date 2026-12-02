# /make-book &lt;slug&gt; [approve]

The orchestrator. Runs or resumes the pipeline for one book and stops at each gate.
Definition: [`.claude/commands/make-book.md`](../../.claude/commands/make-book.md).

## Process

1. **Preflight:** `check.py book` (stop on error) → `state.py approve` if `approve` was
   given → `state.py check`.
2. **Loop:** `state.py next` and act on the answer:

| Answer | Action |
|---|---|
| `complete` | Print the zip path; remind you to upload to Gumroad by hand; stop |
| `gate` | `gate.py`, print the gate and `GATE.md` path, **stop the turn** |
| `run`, status `blocked` | A repair-cap gate is open: print `GATE.md`, stop |
| `run` a stage | Mark it `running`, execute it, record the result, loop |

3. **Executing a stage:**
   - *script*: `python scripts/<script> --slug S`.
   - *agent*: the prompt from `prompt.py` passed verbatim; then the contract check; one
     retry with the error appended; then `failed`.
   - *parallel*: `state.py pending`, then all items dispatched in **one message**; re-check;
     one re-dispatch; then `failed`.
   - *12_validate*: the [repair loop](../agents/repair/process.md), max 2 attempts.
   - *13_cover_sales*: create → render → thumb-check → (render + thumb-check once more if illegible) → check.
   - *14_package*: if refused for budget, mark `failed` and leave `--accept-over-budget` to you.
4. **Recording:** right after every stage, `state.py mark … done --tokens N`
   (mandatory for agent stages), one line of output, then the next stage.

## Rules it keeps

Never skips or reorders stages · never reads chapter prose · never edits book files
itself · never passes a gate in the same turn · never uploads anywhere.
