"""BookForge script tests. Run: pytest tests/  (tools-dependent tests skip if Typst/Pandoc/Java are absent)."""
from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "tiny-book"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))


def have(tool: str) -> bool:
    from lib.common import BookForgeError, find_tool

    try:
        find_tool(tool)
        return True
    except BookForgeError:
        return False


needs_build = pytest.mark.skipif(not (have("typst") and have("pandoc")), reason="typst/pandoc not installed")
needs_java = pytest.mark.skipif(not have("java"), reason="java not installed")


@pytest.fixture
def books(tmp_path, monkeypatch):
    d = tmp_path / "books"
    d.mkdir()
    monkeypatch.setenv("BOOKFORGE_BOOKS_DIR", str(d))
    return d


def run(script: str, slug: str, *args: str, ok: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(stdin=subprocess.DEVNULL, args=[sys.executable, str(ROOT / "scripts" / script), "--slug", slug, *args],
                       capture_output=True, text=True, env=os.environ.copy())
    if ok and r.returncode != 0:
        raise AssertionError(f"{script} failed: {r.stderr}")
    return r


def fixture_book(books: Path, slug: str = "tiny-book", upto: str = "edited") -> Path:
    """Job folder populated with fixture outputs through 04_edited (+verdicts/patches)."""
    import state

    run("init_book.py", slug, "--fixture", "tiny-book")
    d = books / slug
    for sub in ("01_spec", "02_outline", "03_draft", "04_edited", "05_assets", "07_qa"):
        shutil.copytree(FIX / sub, d / sub, dirs_exist_ok=True)
    (d / "01_spec" / "book.yaml").write_text(
        (FIX / "01_spec" / "book.yaml").read_text(encoding="utf-8").replace("slug: tiny-book", f"slug: {slug}"),
        encoding="utf-8")
    for f in (FIX / "04_edited").glob("[0-9]*.md"):
        shutil.copy2(f, d / "03_draft" / f.name)
    assert state.load(slug)
    return d


def write_verdicts(d: Path, overrides: dict[str, str] | None = None) -> None:
    overrides = overrides or {}
    with (d / "07_qa" / "claims.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    with (d / "07_qa" / "claims_verdicts.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "chapter", "sentence", "verdict", "source", "note"])
        w.writeheader()
        for r in rows:
            w.writerow({"id": r["id"], "chapter": r["chapter"], "sentence": r["sentence"],
                        "verdict": overrides.get(r["id"], "externally-verified"), "source": "notes", "note": ""})


# ---------------------------------------------------------------- init / schema / state

def test_init_book_creates_valid_job(books):
    run("init_book.py", "smoke")
    d = books / "smoke"
    for sub in ("00_input", "01_spec", "02_outline/briefs", "03_draft/digests", "04_edited", "05_assets",
                "06_build/bonuses", "07_qa", "08_publish/cover_source", "logs"):
        assert (d / sub).is_dir(), sub
    import state
    st = state.load("smoke")
    assert st["slug"] == "smoke" and all(v["status"] == "pending" for v in st["stages"].values())
    assert run("check.py", "smoke", "book").returncode == 0
    # re-running never clobbers
    (d / "01_spec" / "book.yaml").write_text((d / "01_spec" / "book.yaml").read_text().replace("12", "11", 1))
    run("init_book.py", "smoke")
    assert "chapters: 11" in (d / "01_spec" / "book.yaml").read_text()


def test_book_yaml_missing_fields_named(books):
    run("init_book.py", "bad")
    p = books / "bad" / "01_spec" / "book.yaml"
    p.write_text("slug: bad\ntitle: X\nchapters: 3\n")
    r = run("check.py", "bad", "book", ok=False)
    assert r.returncode == 1
    for field in ("audience", "promise", "voice", "words_total", "trim", "tier", "pen_name"):
        assert f"'{field}'" in r.stderr
    assert len(r.stderr.strip().splitlines()) == 1


def test_state_gates_resume_reset_and_repair_cap(books):
    import state
    run("init_book.py", "s1")
    assert state.next_stage("s1") == {"action": "run", "stage": "00_intake", "status": "pending", "kind": "agent", "run": "intake"}
    state.mark("s1", "00_intake", "done", tokens=100)
    assert state.next_stage("s1")["action"] == "gate"
    assert state.next_stage("s1")["gate"] == "sources_approved"
    state.approve("s1")
    assert state.next_stage("s1")["stage"] == "01_architect"
    state.mark("s1", "01_architect", "running")
    assert state.next_stage("s1")["status"] == "running"  # killed mid-stage -> resumes the same stage
    assert state.repair_attempt("s1", "12_validate")["allowed"]
    assert state.repair_attempt("s1", "12_validate")["allowed"]
    assert not state.repair_attempt("s1", "12_validate")["allowed"]
    r = run("state.py", "s1", "repair", "--stage", "12_validate", ok=False)
    assert r.returncode == 3
    state.reset("s1", "00_intake")
    st = state.load("s1")
    assert st["gates"]["sources_approved"] is False and st["stages"]["00_intake"]["status"] == "pending"
    with pytest.raises(Exception):
        state.mark("s1", "99_nope", "done")
    from lib.common import BookForgeError
    with pytest.raises(BookForgeError, match="--tokens"):
        state.mark("s1", "00_intake", "done")       # agent stage cannot close without tokens
    state.mark("s1", "00_intake", "done", tokens=10, tokens_estimated=True)
    assert state.load("s1")["stages"]["00_intake"]["tokens_estimated"] is True


def test_state_schema_rejects_bad_status(books):
    import state
    from lib.common import BookForgeError
    run("init_book.py", "s2")
    st = state.load("s2")
    st["stages"]["00_intake"]["status"] = "finished"
    with pytest.raises(BookForgeError):
        state.save("s2", st)


# ---------------------------------------------------------------- per-script

def test_check_outline_and_word_target_sum(books):
    d = fixture_book(books)
    assert run("check.py", "tiny-book", "outline").returncode == 0
    o = json.loads((d / "02_outline" / "outline.json").read_text())
    o["chapters"][0]["words_target"] = 2000
    (d / "02_outline" / "outline.json").write_text(json.dumps(o))
    r = run("check.py", "tiny-book", "outline", ok=False)
    assert r.returncode == 1 and "±5%" in r.stderr


def test_digest_bundle_ok_and_caps(books):
    d = fixture_book(books)
    r = run("digest_bundle.py", "tiny-book")
    assert "3 chapters" in r.stdout
    b = json.loads((d / "03_draft" / "digest_bundle.json").read_text())
    assert b["tokens_estimate"] < 4000
    dg = json.loads((d / "03_draft" / "digests" / "02.json").read_text())
    dg["unresolved"] = ["word " * 320]
    (d / "03_draft" / "digests" / "02.json").write_text(json.dumps(dg))
    r = run("digest_bundle.py", "tiny-book", ok=False)
    assert r.returncode == 1 and "cap 300" in r.stderr


def test_digest_bundle_token_cap(books, monkeypatch):
    fixture_book(books)
    import digest_bundle
    from lib.common import BookForgeError
    monkeypatch.setattr(digest_bundle, "MAX_TOKENS", 50)
    with pytest.raises(BookForgeError, match="tokens"):
        digest_bundle.bundle("tiny-book")


def test_extract_claims(books):
    d = fixture_book(books)
    run("extract_claims.py", "tiny-book")
    with (d / "07_qa" / "claims.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows and list(rows[0]) == ["id", "chapter", "sentence", "kind"]
    text = {n: " ".join(p.read_text(encoding="utf-8").split()) for n, p in
            ((int(p.name[:2]), p) for p in (d / "04_edited").glob("[0-9]*.md"))}
    for r in rows:
        assert r["sentence"] in text[int(r["chapter"])], "sentence must be verbatim"
    kinds = {k for r in rows for k in r["kind"].split("|")}
    assert {"citation", "date", "number"} <= kinds


def test_extract_claims_flags_forbidden_topic(books):
    d = fixture_book(books)
    p = d / "04_edited" / "03-reading-last-year.md"
    p.write_text(p.read_text(encoding="utf-8") + "\nThis method gives guaranteed yields every year.\n", encoding="utf-8")
    run("extract_claims.py", "tiny-book")
    rows = list(csv.DictReader((d / "07_qa" / "claims.csv").open(encoding="utf-8")))
    assert any("forbidden" in r["kind"] and "guaranteed yields" in r["sentence"] for r in rows)


def test_apply_patches_all_or_nothing(books):
    d = fixture_book(books)
    ch1 = d / "04_edited" / "01-why-gardens-forget.md"
    before = ch1.read_text(encoding="utf-8")
    run("apply_patches.py", "tiny-book")
    after = ch1.read_text(encoding="utf-8")
    assert "Studies of memory suggest" in after and "Researchers who study recall" not in after
    # absent find -> abort, nothing written
    ch1.write_text(before, encoding="utf-8")
    patches = json.loads((d / "07_qa" / "patches.json").read_text())
    patches.append({"file": 2, "find": "this sentence does not exist", "replace": "x", "reason": "test"})
    (d / "07_qa" / "patches.json").write_text(json.dumps(patches))
    r = run("apply_patches.py", "tiny-book", ok=False)
    assert r.returncode == 1 and "no files changed" in r.stderr
    assert ch1.read_text(encoding="utf-8") == before
    # ambiguous find -> abort
    patches[-1] = {"file": 2, "find": "the", "replace": "x", "reason": "test"}
    (d / "07_qa" / "patches.json").write_text(json.dumps(patches))
    r = run("apply_patches.py", "tiny-book", ok=False)
    assert "ambiguous" in r.stderr and ch1.read_text(encoding="utf-8") == before


def test_assemble(books):
    d = fixture_book(books)
    run("assemble.py", "tiny-book")
    ms = (d / "06_build" / "manuscript.md").read_text(encoding="utf-8")
    assert "# Why Gardens Forget {#ch-01}" in ms and "{#ch-03}" in ms
    assert "[^c01-1]" in ms and "[^c02-1]:" in ms and "[^1]" not in ms
    assert "](../05_assets/fig-01.svg){#fig-01}" in ms
    assert ms.index("{#ch-01}") < ms.index("{#ch-02}") < ms.index("{#ch-03}") < ms.index("About the Author")
    assert "{{" not in ms


def test_prompt_prefix_stable_and_scoped(books):
    d = fixture_book(books)
    import prompt
    p1 = prompt.build("tiny-book", "chapter-writer", "1")
    p3 = prompt.build("tiny-book", "chapter-writer", "3")
    pre = p1[: p1.index("</bookforge-prefix>")]
    assert p3.startswith(pre), "prefix must be byte-identical across chapters"
    assert (d / "02_outline/briefs/01.md").read_text(encoding="utf-8").strip() in p1
    for other in ("02.md", "03.md"):
        assert (d / "02_outline/briefs" / other).read_text(encoding="utf-8").splitlines()[2] not in p1
    for agent, item in [("intake", None), ("architect", None), ("structural-editor", None),
                        ("line-editor", "2"), ("fact-auditor", None), ("asset-builder", "fig-01"), ("cover-sales", None)]:
        assert prompt.build("tiny-book", agent, item).startswith("<bookforge-prefix>")
    le = prompt.build("tiny-book", "line-editor", "3")
    assert '"chapter": 3' in le and '"chapter": 1' not in le


def test_gate_file(books):
    import state
    fixture_book(books)
    state.mark("tiny-book", "00_intake", "done", tokens=500)
    run("gate.py", "tiny-book")
    g = (books / "tiny-book" / "07_qa" / "GATE.md").read_text(encoding="utf-8")
    assert "Gate 1 of 3" in g and "/make-book tiny-book approve" in g and len(g.splitlines()) <= 30
    assert state.load("tiny-book")["stages"]["01_architect"]["status"] == "blocked"
    state.approve("tiny-book")
    assert state.load("tiny-book")["stages"]["01_architect"]["status"] == "pending"
    assert not (books / "tiny-book" / "07_qa" / "GATE.md").exists()


# ---------------------------------------------------------------- validate: seeded defects

def _text_ready(books) -> Path:
    d = fixture_book(books)
    run("apply_patches.py", "tiny-book")
    run("extract_claims.py", "tiny-book")
    write_verdicts(d)
    run("assemble.py", "tiny-book")
    return d


def _validate_text(slug="tiny-book") -> dict:
    run("validate.py", slug, "--skip", "epubcheck,pdf", ok=False)
    return json.loads((Path(os.environ["BOOKFORGE_BOOKS_DIR"]) / slug / "07_qa" / "validation.json").read_text())


def failed(rep: dict) -> set[str]:
    return {f["check"] for f in rep["blocking_failures"]}


def test_validate_text_checks_clean(books):
    _text_ready(books)
    rep = _validate_text()
    assert rep["ok"], rep["blocking_failures"]


def test_validate_fails_duplicated_chapter(books):
    d = _text_ready(books)
    ch1 = (d / "04_edited" / "01-why-gardens-forget.md").read_text(encoding="utf-8")
    ch3 = d / "04_edited" / "03-reading-last-year.md"
    ch3.write_text(ch3.read_text(encoding="utf-8") + "\n" + ch1.split("\n", 1)[1].split("[^1]:")[0].replace("[^1]", ""), encoding="utf-8")
    run("assemble.py", "tiny-book")
    rep = _validate_text()
    assert "duplicates" in failed(rep)
    dup = next(f for f in rep["blocking_failures"] if f["check"] == "duplicates")
    assert "04_edited/03-reading-last-year.md" in dup["files"]


def test_validate_fails_dangling_figure(books):
    d = _text_ready(books)
    ch = d / "04_edited" / "03-reading-last-year.md"
    ch.write_text(ch.read_text(encoding="utf-8").replace("## Planning in late winter", "![fig-09](../05_assets/fig-09.svg)\n\n## Planning in late winter"), encoding="utf-8")
    run("assemble.py", "tiny-book")
    rep = _validate_text()
    assert "links" in failed(rep)
    assert "04_edited/03-reading-last-year.md" in next(f for f in rep["blocking_failures"] if f["check"] == "links")["files"]


def test_validate_fails_todo(books):
    d = _text_ready(books)
    ch = d / "04_edited" / "02-the-weekly-page.md"
    ch.write_text(ch.read_text(encoding="utf-8").replace("Name your beds\n", "Name your beds\n\nTODO add a bed map example.\n"), encoding="utf-8")
    run("assemble.py", "tiny-book")
    assert "placeholders" in failed(_validate_text())


def test_validate_fails_orphaned_footnote(books):
    d = _text_ready(books)
    ch = d / "04_edited" / "03-reading-last-year.md"
    ch.write_text(ch.read_text(encoding="utf-8") + "\n[^9]: A definition nothing points to.\n", encoding="utf-8")
    run("assemble.py", "tiny-book")
    assert "footnotes" in failed(_validate_text())
    ch.write_text(ch.read_text(encoding="utf-8").replace("[^9]: A definition nothing points to.\n", "") .replace("Records are only half", "Records[^7] are only half"), encoding="utf-8")
    run("assemble.py", "tiny-book")
    assert "footnotes" in failed(_validate_text())


def test_validate_fails_false_claim_left_in_text(books):
    d = _text_ready(books)
    rows = list(csv.DictReader((d / "07_qa" / "claims.csv").open(encoding="utf-8")))
    write_verdicts(d, {rows[1]["id"]: "false"})
    assert "claims" in failed(_validate_text())


def test_validate_fails_word_count(books):
    d = _text_ready(books)
    y = d / "01_spec" / "book.yaml"
    y.write_text(y.read_text().replace("words_total: 2100", "words_total: 5000"))
    assert "wordcount" in failed(_validate_text())


def test_banned_pattern_parse():
    import validate
    pats = validate.banned_patterns((ROOT / "templates" / "style.md.example").read_text(encoding="utf-8"))
    assert len(pats) >= 7
    hit = [p for p, _, _ in pats if p.search("This is not just a habit, but a system.")]
    assert hit


# ---------------------------------------------------------------- build / full validate

@needs_build
def test_build_pdf_and_epub(books):
    _text_ready(books)
    run("build.py", "tiny-book")
    d = books / "tiny-book" / "06_build"
    assert (d / "book.pdf").stat().st_size > 10_000 and (d / "book.epub").stat().st_size > 5_000
    run("validate.py", "tiny-book", "--skip", "epubcheck")
    from pypdf import PdfReader
    r = PdfReader(str(d / "book.pdf"))
    assert abs(float(r.pages[0].mediabox.width) - 5.83 * 72) < 1.5
    assert {"ch-01", "ch-02", "ch-03"} <= set(r.named_destinations)


@needs_build
def test_build_print_trim_geometry(books):
    d = _text_ready(books)
    y = d / "01_spec" / "book.yaml"
    y.write_text(y.read_text().replace("trim: screen", "trim: 6x9"))
    run("build.py", "tiny-book", "--pdf-only")
    run("validate.py", "tiny-book", "--skip", "epubcheck")
    from pypdf import PdfReader
    p = PdfReader(str(d / "06_build" / "book.pdf")).pages[0]
    assert (round(float(p.mediabox.width)), round(float(p.mediabox.height))) == (432, 648)


@needs_build
@needs_java
def test_full_validate_with_epubcheck(books):
    _text_ready(books)
    run("build.py", "tiny-book")
    r = run("validate.py", "tiny-book")
    assert "KPI 1  Build integrity      12/12" in r.stdout or "10/10 sub-checks" in r.stdout


@needs_build
def test_render_cover_and_package(books):
    d = _text_ready(books)
    shutil.copytree(FIX / "08_publish", d / "08_publish", dirs_exist_ok=True)
    run("render_cover.py", "tiny-book")
    import render_cover
    assert render_cover.png_size(d / "08_publish" / "cover.png") == (1600, 2560)
    assert render_cover.png_size(d / "08_publish" / "cover@2x.png") == (3200, 5120)
    assert render_cover.png_size(d / "08_publish" / "cover-thumb-150.png") == (150, 240)
    assert run("check.py", "tiny-book", "cover").returncode == 0
    run("build.py", "tiny-book")
    if have("java"):
        run("package.py", "tiny-book")
        import zipfile
        names = zipfile.ZipFile(d / "06_build" / "tiny-book-v1.0.zip").namelist()
        assert {"tiny-book-v1.0/tiny-book.pdf", "tiny-book-v1.0/tiny-book.epub", "tiny-book-v1.0/cover.png"} <= set(names)


# ---------------------------------------------------------------- pipeline: gates, resume, crash, repair

@needs_build
@needs_java
def test_pipeline_gates_resume_and_crash(books):
    import smoke_run
    import state
    run("init_book.py", "smoke", "--fixture", "tiny-book")
    out = smoke_run.drive("smoke")
    assert out == {"stopped": "sources_approved", "ran": ["00_intake"]}
    assert "Gate 1 of 3" in (books / "smoke" / "07_qa" / "GATE.md").read_text()
    assert smoke_run.drive("smoke")["ran"] == []           # re-run without approval: stays at gate
    out = smoke_run.drive("smoke", approve=True)
    assert out == {"stopped": "outline_approved", "ran": ["01_architect"]}
    # crash in the middle of the parallel draft stage
    out = smoke_run.drive("smoke", approve=True, crash_in="02_draft")
    assert out["stopped"] == "crash:02_draft"
    st = state.load("smoke")["stages"]["02_draft"]
    assert st["status"] == "running"
    done_before, pending_before = state.pending_items("smoke", "02_draft")
    assert done_before and pending_before
    first_draft = books / "smoke" / "03_draft" / "01-why-gardens-forget.md"
    mtime = first_draft.stat().st_mtime_ns
    # crash again later, in a script stage
    out = smoke_run.drive("smoke", crash_in="11_build")
    assert out["stopped"] == "crash:11_build"
    assert out["ran"][0] == "02_draft" and "10_assemble" in out["ran"]
    assert first_draft.stat().st_mtime_ns == mtime, "completed chapter was redone"
    out = smoke_run.drive("smoke")
    assert out["ran"][0] == "11_build", "must resume at the interrupted stage"
    assert out["stopped"] == "final_read"
    assert "Gate 3 of 3" in (books / "smoke" / "07_qa" / "GATE.md").read_text()
    out = smoke_run.drive("smoke", approve=True)
    assert out == {"stopped": "complete", "ran": ["14_package"]}
    assert (books / "smoke" / "06_build" / "smoke-v1.0.zip").exists()
    # state.json valid at the end
    assert all(v["status"] == "done" for v in state.load("smoke")["stages"].values())


@needs_build
@needs_java
def test_pipeline_repair_loop(books):
    import smoke_run
    import state
    run("init_book.py", "rep", "--fixture", "tiny-book")
    smoke_run.drive("rep")
    smoke_run.drive("rep", approve=True)
    smoke_run.drive("rep", approve=True, crash_in="06_claims")      # stop after line edit
    ch = books / "rep" / "04_edited" / "02-the-weekly-page.md"
    ch.write_text(ch.read_text(encoding="utf-8").replace("Name your beds\n", "Name your beds\n\nSee the map TODO here.\n"), encoding="utf-8")
    out = smoke_run.drive("rep")
    assert out["stopped"] == "final_read"
    assert state.load("rep")["repair_attempts"]["12_validate"] == 1
    assert "TODO" not in ch.read_text(encoding="utf-8")


# ---------------------------------------------------------------- the 10 KPIs (KPIS.md): each floor fails on a seeded defect

def warned(rep: dict) -> set[str]:
    return {w["check"] for w in rep["warnings"]}


def kpi(rep: dict, n: int) -> dict:
    return next(k for k in rep["kpis"] if k["kpi"] == n)


def _edit(d: Path, n: int, fn) -> Path:
    p = next((d / "04_edited").glob(f"{n:02d}-*.md"))
    p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")
    run("assemble.py", "tiny-book")
    return p


def test_kpi_scorecard_shape(books):
    _text_ready(books)
    rep = _validate_text()
    assert rep["ok"], rep["blocking_failures"]
    assert [k["kpi"] for k in rep["kpis"]] == list(range(1, 11))
    assert len(kpi(rep, 1)["subchecks"]) == 12
    m = json.loads((books / "tiny-book" / "07_qa" / "metrics.json").read_text())
    assert len(m["summary"]) == 10 and m["ships"] is True
    # the fixture's real weaknesses surface as warnings, not silence
    assert {"length_target", "promise_evidence", "texture"} <= warned(rep)


# KPI 1: build integrity
def test_kpi1_formatting_and_leakage(books):
    d = _text_ready(books)
    _edit(d, 2, lambda t: t.replace("## Name your beds", "# Name your beds\n\n<div>raw</div>"))
    _edit(d, 1, lambda t: t.replace("Every spring you start", "Sure! Here's the revised chapter. Every spring you start"))
    rep = _validate_text()
    assert {"formatting", "leakage"} <= failed(rep)
    assert all(f["kpi"] == 1 for f in rep["blocking_failures"] if f["check"] in ("formatting", "leakage"))


def test_kpi1_figure_integrity_and_hard_svg_lint(books):
    d = _text_ready(books)
    (d / "05_assets" / "fig-01.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><title>t</title><image href="http://x.test/a.png"/></svg>')
    assert "figures" in failed(_validate_text())
    _edit(d, 3, lambda t: t + "\n![fig-07](../05_assets/fig-07.svg)\n")
    (d / "05_assets" / "fig-07.svg").write_text((FIX / "05_assets" / "fig-01.svg").read_text())
    detail = next(f for f in _validate_text()["blocking_failures"] if f["check"] == "figures")["detail"]
    assert "unrequested figure fig-07" in detail and "orphan" in detail


def test_kpi1_citation_to_missing_source(books, monkeypatch):
    monkeypatch.setenv("BOOKFORGE_OFFLINE", "1")
    d = _text_ready(books)
    _edit(d, 2, lambda t: t.replace("[^1]: Fixture notes, page 3", "[^1]: 00_input/missing-study.pdf p3"))
    assert "links" in failed(_validate_text())


def test_kpi1_cover_required_at_package_time(books):
    _text_ready(books)
    r = run("validate.py", "tiny-book", "--skip", "epubcheck,pdf", "--cover", ok=False)
    assert r.returncode == 1
    rep = json.loads((books / "tiny-book" / "07_qa" / "validation.json").read_text())
    assert {"cover_renders", "cover_legible"} <= failed(rep)


# KPI 2: length discipline
def test_kpi2_chapter_floor_75(books):
    d = _text_ready(books)
    _edit(d, 3, lambda t: t.split("## Checking the page before you sow")[0])
    rep = _validate_text()
    assert "wordcount" in failed(rep)
    assert any("floor 75%" in f["detail"] for f in rep["blocking_failures"] if f["check"] == "wordcount")


def test_kpi2_directional_drift(books):
    d = _text_ready(books)
    o = json.loads((d / "02_outline" / "outline.json").read_text())
    for c in o["chapters"]:
        c["words_target"] = 740
    (d / "02_outline" / "outline.json").write_text(json.dumps(o))
    y = d / "01_spec" / "book.yaml"
    y.write_text(y.read_text().replace("words_total: 2100", "words_total: 2050"))
    rep = _validate_text()
    assert rep["ok"] and "length_drift" in warned(rep)


# KPI 3: promise coverage
def test_kpi3_unserved_promise_part(books):
    d = _text_ready(books)
    o = json.loads((d / "02_outline" / "outline.json").read_text())
    for c in o["chapters"]:
        c["serves"] = ["p1"]
    (d / "02_outline" / "outline.json").write_text(json.dumps(o))
    r = run("check.py", "tiny-book", "outline", ok=False)
    assert r.returncode == 1 and "p2" in r.stderr
    assert "promise" in failed(_validate_text())


# KPI 4: redundancy index
def test_kpi4_paragraph_repeats_and_term_variants(books):
    d = _text_ready(books)
    from lib.metrics import paragraphs
    ch1 = next((d / "04_edited").glob("01-*.md")).read_text(encoding="utf-8")
    long_paras = [p for p in ch1.split("\n\n") if len(p.split()) >= 40 and not p.startswith(("#", ">", "["))][:3]
    _edit(d, 3, lambda t: t.replace("## Growing the notebook over years", "\n\n".join(long_paras) + "\n\n## Growing the notebook over years"))
    _edit(d, 2, lambda t: t.replace("Give every bed, row, or container", "Give every bed-name, row, or container"))
    rep = _validate_text()
    assert "paragraph_repeats" in failed(rep)
    assert kpi(rep, 4)["value"]["paragraph_repeat_rate"] > 0.05


# KPI 5: prose texture
def test_kpi5_texture_scoring():
    import validate
    flat = "\n\n".join(" ".join(f"You write the note for bed {i} today." for i in range(5)) for _ in range(8))
    t = validate.texture("# T\n\n" + flat)
    assert t["score"] <= 1 and not t["passed"]["sentence_sd"] and not t["passed"]["opener_share"]


# KPI 6: AI-tell density
def test_kpi6_ai_tells(books):
    d = _text_ready(books)
    tells = "\n\n".join(["Moreover, it's important to note that this is not just a notebook, but a system."] * 4)
    _edit(d, 1, lambda t: t.replace("## What a garden notebook is", tells + "\n\n## What a garden notebook is"))
    rep = _validate_text()
    assert {"ai_tells", "pattern_cap"} <= warned(rep) and rep["ok"]


# KPI 7: hallucination rate
def test_kpi7_seeded_false_claim_extracted_and_blocked(books):
    d = _text_ready(books)
    false_claim = "According to NASA, 90% of gardeners doubled their yields in 2019."
    _edit(d, 3, lambda t: t.replace("## Growing the notebook over years", false_claim + "\n\n## Growing the notebook over years"))
    run("extract_claims.py", "tiny-book")
    rows = list(csv.DictReader((d / "07_qa" / "claims.csv").open(encoding="utf-8")))
    hit = [r for r in rows if "NASA" in r["sentence"]]
    assert hit, "extractor must find the seeded claim"
    write_verdicts(d, {hit[0]["id"]: "false"})
    rep = _validate_text()
    assert "claims" in failed(rep)
    write_verdicts(d, {r["id"]: "unverified" for r in rows[:6]})
    rep = _validate_text()
    assert "hallucination_broad" in warned(rep)
    assert kpi(rep, 7)["value"]["strict_per_1k"] == 0


def test_kpi7_extraction_density_and_verdict_split(books):
    d = _text_ready(books)
    rows = list(csv.DictReader((d / "07_qa" / "claims.csv").open(encoding="utf-8")))
    write_verdicts(d, {rows[0]["id"]: "source-faithful", rows[1]["id"]: "not-a-claim"})
    v = kpi(_validate_text(), 7)["value"]
    assert v["source_faithful"] == 1 and v["real_claims"] == len(rows) - 1
    (d / "07_qa" / "claims.csv").write_text("id,chapter,sentence,kind\n")
    assert "extraction_density" in warned(_validate_text())


def test_kpi7_check_rejects_old_verdict(books):
    d = _text_ready(books)
    rows = list(csv.DictReader((d / "07_qa" / "claims.csv").open(encoding="utf-8")))
    write_verdicts(d, {rows[0]["id"]: "verified"})
    r = run("check.py", "tiny-book", "audit", ok=False)
    assert r.returncode == 1 and "illegal verdicts" in r.stderr


# KPI 8: source overlap
def test_kpi8_source_overlap(books):
    d = _text_ready(books)
    copied = ("Weekly two-page spread: actions left, observations right. Week numbers rather than dates. "
              "Named beds with a map on the inside cover. Anecdote: one gardener counted germination in bed A; "
              "early sowings came up at roughly half the rate of later sowings.")
    _edit(d, 2, lambda t: t.replace("## Name your beds", copied + "\n\n## Name your beds"))
    rep = _validate_text()
    assert "source_overlap" in warned(rep) and kpi(rep, 8)["value"]["longest_run"] >= 25


# KPI 9: cost per book
def test_kpi9_cost_floor(books):
    import state
    _text_ready(books)
    state.mark("tiny-book", "02_draft", "partial", tokens=800_000)
    rep = _validate_text()
    assert "cost" in warned(rep) and rep["ok"]
    v = kpi(rep, 9)["value"]
    assert v["tokens_total"] == 800_000 and v["draft_edit_share"] == 1.0


@needs_build
@needs_java
def test_kpi9_package_refuses_over_budget(books):
    import smoke_run
    import state
    run("init_book.py", "cb", "--fixture", "tiny-book")
    smoke_run.drive("cb")
    smoke_run.drive("cb", approve=True)
    assert smoke_run.drive("cb", approve=True)["stopped"] == "final_read"
    state.mark("cb", "05_line_edit", "done", tokens=900_000)
    state.approve("cb")
    r = run("package.py", "cb", ok=False)
    assert r.returncode == 1 and "--accept-over-budget" in r.stderr
    run("package.py", "cb", "--accept-over-budget")
    assert (books / "cb" / "06_build" / "cb-v1.0.zip").exists()


def test_metric_units():
    from lib import metrics as M
    mono = " ".join(f"You add item {i} to the list today." for i in range(30))
    o = M.openers(mono)
    assert o["top"] == "you" and o["top_share"] == 1.0 and M.opener_issue(o)
    assert M.mattr(" ".join(["garden notebook entry"] * 200)) < 0.1
    para = ("A weekly spread keeps your notes short and comparable across seasons, which matters because memory "
            "drops the routine facts that decide what you plant next spring in each bed and row of the garden plot, "
            "and a written page is the only record that survives a busy summer intact.")
    r = M.redundancy({1: para + " One.", 2: para + " Two."})
    assert r["redundant"] == 1
    assert M.term_variants({1: "Use the bed name.", 2: "Use the bed-name."}, ["bed name"])
    assert M.edit_rate("a b c d", "a b x d")["changed"] == 1
    assert M.leakage("I hope this helps!") and not M.leakage("The bed helps the beans.")
    assert M.flat_paragraphs("\n\n".join(["word " * 50] * 5)) and not M.flat_paragraphs("\n\n".join("word " * n for n in (10, 80, 30, 120)))


# KPI 10: human edit rate
@needs_build
@needs_java
def test_kpi10_human_edit_rate(books):
    import smoke_run
    import human_edits
    run("init_book.py", "he", "--fixture", "tiny-book")
    smoke_run.drive("he")
    smoke_run.drive("he", approve=True)                        # stops at gate 2, snapshot taken
    o = books / "he" / "02_outline" / "outline.json"
    o.write_text(o.read_text().replace("Chapter 3 closes the loop", "Chapter 3 finishes the method"))
    smoke_run.drive("he", approve=True, crash_in="02_draft")   # approve measures the edit
    s = human_edits.summary("he")
    assert s["outline_rate"] > 0 and s["prose_rate"] == 0
    log = json.loads((books / "he" / "07_qa" / "human_edits.json").read_text())
    assert "02_outline/outline.json" in next(r for r in log if r["gate"] == "outline_approved")["files_changed"]
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "scorecard.py"), "--all"], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, env=os.environ.copy())
    assert "book" in r.stdout
