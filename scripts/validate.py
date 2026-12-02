#!/usr/bin/env python3
"""Validate a built book against the 10 BookForge KPIs (KPIS.md).

Writes 07_qa/validation.json (every KPI, its sub-checks, floor and target status) and
07_qa/metrics.json (numeric scorecard). Exits 1 when any blocking floor fails.

  KPI 1 Build integrity     block   12 sub-checks, all must pass (cover checks apply from stage 13)
  KPI 2 Length discipline   block   total +/-10%, chapter >= 75% of target
  KPI 3 Promise coverage    block   every promise part served; target: >= 65% key-term evidence
  KPI 4 Redundancy index    block   chapter pair Jaccard < 0.18, paragraph repeats <= 5%
  KPI 5 Prose texture       warn    >= 3 of 4 (sentence SD, Flesch, MATTR, opener share)
  KPI 6 AI-tell density     warn    <= 2.0 hits / 1k words
  KPI 7 Hallucination rate  block   strict claims surviving patch = 0; warn broad > 2.0 / 1k
  KPI 8 Source overlap      warn    longest verbatim run < 25 words, chapter share < 10%
  KPI 9 Cost per book       report  floor enforced by package.py (<= 700k tokens, <= $10)
  KPI 10 Human edit rate    report

--skip a,b   skip named sub-checks (e.g. epubcheck,pdf; tests only, never in the pipeline)
--cover      require the cover sub-checks (package.py uses this)
Set BOOKFORGE_OFFLINE=1 to skip fetching footnote URLs.
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import metrics as M  # noqa: E402
from lib import readability, shingle  # noqa: E402
from lib.common import (  # noqa: E402
    FOOTNOTE_DEF_RE, FOOTNOTE_REF_RE, IMAGE_RE, LINK_RE, ROOT, BookForgeError, base_parser,
    chapter_files, find_tool, load_book, load_outline, normalize_ws, require_book, run_main,
    word_count, write_json,
)
from build import TRIMS  # noqa: E402
from lib.metrics import VERDICTS  # noqa: E402

EPUBCHECK_VERSION = "5.1.0"
EPUBCHECK_URL = f"https://github.com/w3c/epubcheck/releases/download/v{EPUBCHECK_VERSION}/epubcheck-{EPUBCHECK_VERSION}.zip"
CACHE = ROOT / ".cache"
DUP_THRESHOLD = 0.18
WORD_TOLERANCE = 0.10
PLACEHOLDER_RE = re.compile(r"\{\{|\bTODO\b|\bTKTK\b|\[insert", re.I)
REMOVE_VERDICTS = {"false", "unverifiable-remove"}




class Ctx:
    def __init__(self, slug: str, skip=(), require_cover: bool = False):
        self.slug = slug
        self.skip = set(skip)
        self.require_cover = require_cover
        self.d = require_book(slug)
        self.book = load_book(slug)
        self.outline = load_outline(slug)
        self.build = self.d / "06_build"
        self.ms_path = self.build / "manuscript.md"
        self.chapters = chapter_files(self.d / "04_edited")

    @property
    def manuscript(self) -> str:
        if not self.ms_path.exists():
            raise BookForgeError("06_build/manuscript.md missing; run assemble.py")
        return self.ms_path.read_text(encoding="utf-8")

    def chapter_texts(self) -> dict[int, str]:
        return {n: p.read_text(encoding="utf-8") for n, p in self.chapters.items()}

    def rel(self, p: Path) -> str:
        return p.relative_to(self.d).as_posix()


def result(ok: bool, detail: str, files=None, **extra) -> dict:
    return {"ok": ok, "detail": detail, "files": sorted(set(files or [])), **extra}


# ---------------------------------------------------------------- blocking checks

def epubcheck_jar() -> Path:
    jar = CACHE / f"epubcheck-{EPUBCHECK_VERSION}" / "epubcheck.jar"
    if jar.exists():
        return jar
    CACHE.mkdir(parents=True, exist_ok=True)
    zpath = CACHE / f"epubcheck-{EPUBCHECK_VERSION}.zip"
    print(f"fetching epubcheck {EPUBCHECK_VERSION} (first run only)", file=sys.stderr)
    req = urllib.request.Request(EPUBCHECK_URL, headers={"User-Agent": "bookforge-validate"})
    with urllib.request.urlopen(req, timeout=120) as r:
        zpath.write_bytes(r.read())
    with zipfile.ZipFile(zpath) as z:
        z.extractall(CACHE)
    zpath.unlink()
    if not jar.exists():
        raise BookForgeError(f"epubcheck archive did not contain {jar.name}")
    return jar


def check_epubcheck(c: Ctx) -> dict:
    epub = c.build / "book.epub"
    if not epub.exists():
        return result(False, "06_build/book.epub missing; run build.py")
    out = c.d / "07_qa" / "epubcheck.json"
    r = subprocess.run(stdin=subprocess.DEVNULL, args=
        [find_tool("java"), "-jar", str(epubcheck_jar()), str(epub), "--json", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    msgs = []
    if out.exists():
        data = json.loads(out.read_text(encoding="utf-8"))
        msgs = [m for m in data.get("messages", []) if m.get("severity") in ("ERROR", "FATAL")]
    if r.returncode != 0 or msgs:
        first = "; ".join(f"{m['ID']}: {m['message']}" for m in msgs[:3]) or r.stderr.strip()[-300:]
        return result(False, f"{len(msgs)} epubcheck errors: {first}", ["06_build/manuscript.md"])
    return result(True, f"epubcheck {EPUBCHECK_VERSION}: no errors")


def check_pdf(c: Ctx) -> dict:
    from pypdf import PdfReader

    pdf = c.build / "book.pdf"
    if not pdf.exists():
        return result(False, "06_build/book.pdf missing; run build.py",
                      parts={"pdf_geometry": False, "pdf_fonts": False, "pdf_empty_pages": False})
    r = PdfReader(str(pdf))
    w_in, h_in = TRIMS[c.book["trim"]]
    problems, unembedded = [], set()
    geom = empty = 0
    for i, page in enumerate(r.pages, 1):
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        if abs(w - w_in * 72) > 1.5 or abs(h - h_in * 72) > 1.5:
            geom += 1
            problems.append(f"page {i} is {w:.0f}x{h:.0f}pt, expected {w_in * 72:.0f}x{h_in * 72:.0f}pt")
        contents = page.get_contents()
        if contents is None or len(contents.get_data()) == 0:
            empty += 1
            problems.append(f"page {i} has a zero-byte content stream")
        fonts = (page.get("/Resources") or {}).get("/Font") or {}
        for name, ref in dict(fonts).items():
            f = ref.get_object()
            if f.get("/Subtype") == "/Type3":
                continue
            desc = f.get("/FontDescriptor")
            if desc is None and "/DescendantFonts" in f:
                desc = f["/DescendantFonts"][0].get_object().get("/FontDescriptor")
            desc = desc.get_object() if desc is not None else {}
            if not any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                unembedded.add(str(f.get("/BaseFont", name)))
    if unembedded:
        problems.append("fonts not embedded: " + ", ".join(sorted(unembedded)))
    parts = {"pdf_geometry": geom == 0, "pdf_fonts": not unembedded, "pdf_empty_pages": empty == 0}
    if problems:
        return result(False, "; ".join(problems[:5]), ["templates/book.typ"], parts=parts, pages=len(r.pages))
    return result(True, f"{len(r.pages)} pages, {c.book['trim']} geometry, all fonts embedded", parts=parts, pages=len(r.pages))


def heading_ids(md: str) -> set[str]:
    ids = set(re.findall(r"\{[^}]*#([A-Za-z][\w:.-]*)[^}]*\}", md))
    for m in re.finditer(r"^#{1,6}\s+(.*?)\s*(\{[^}]*\})?\s*$", md, re.M):
        if m.group(2) and "#" in m.group(2):
            continue
        auto = re.sub(r"[^\w\s-]", "", m.group(1).lower()).strip()
        auto = re.sub(r"\s+", "-", auto)
        auto = re.sub(r"^[^a-z]+", "", auto)
        ids.add(auto or "section")
    return ids


def check_links(c: Ctx) -> dict:
    md = c.manuscript
    problems, files = [], ["06_build/manuscript.md"]
    ids = heading_ids(md)
    # every outline chapter has its anchored heading (TOC source)
    for ch in c.outline["chapters"]:
        if f"ch-{ch['n']:02d}" not in ids:
            problems.append(f"chapter {ch['n']} heading missing from manuscript (TOC entry would not resolve)")
    # internal links
    for m in LINK_RE.finditer(md):
        target = m.group(2)
        if target.startswith("#") and target[1:] not in ids:
            problems.append(f"dangling internal link {target}")
            files += [c.rel(p) for p in c.chapters.values() if target in p.read_text(encoding="utf-8")]
    # figures
    for m in IMAGE_RE.finditer(md):
        target = m.group(2)
        if re.match(r"[a-z]+://", target):
            continue
        if not (c.build / target).resolve().is_file():
            problems.append(f"dangling figure reference {target}")
            name = Path(target).name
            files += [c.rel(p) for p in c.chapters.values() if name in p.read_text(encoding="utf-8")]
    # PDF outline (bookmarks / TOC) destinations resolve to real pages
    pdf = c.build / "book.pdf"
    if pdf.exists():
        from pypdf import PdfReader

        r = PdfReader(str(pdf))

        def walk(items):
            for o in items:
                if isinstance(o, list):
                    yield from walk(o)
                else:
                    yield o
        titles = []
        for o in walk(r.outline):
            titles.append(o.title)
            try:
                if r.get_destination_page_number(o) is None:
                    problems.append(f"PDF outline entry '{o.title}' has no page")
            except Exception:
                problems.append(f"PDF outline entry '{o.title}' does not resolve")
        chapter_titles = {normalize_ws(t) for t in titles}
        for m in re.finditer(r"^#\s+(.*?)\s*\{#ch-(\d+)\}\s*$", md, re.M):
            plain = normalize_ws(re.sub(r"[*_`]", "", m.group(1)))
            if plain not in chapter_titles:
                problems.append(f"PDF outline lacks chapter '{plain}'")
        toc_links = sum(
            1 for page in r.pages for a in (page.get("/Annots") or [])
            if a.get_object().get("/Subtype") == "/Link" and "/URI" not in (a.get_object().get("/A") or {})
        )
        if toc_links < len(c.outline["chapters"]):
            problems.append(f"PDF has {toc_links} internal links; expected at least one per chapter in the TOC")
        for page_no, page in enumerate(r.pages, 1):
            for a in page.get("/Annots") or []:
                a = a.get_object()
                if a.get("/Subtype") != "/Link":
                    continue
                dest = a.get("/Dest")
                action = a.get("/A")
                if dest is None and action is not None and action.get_object().get("/S") == "/GoTo":
                    dest = action.get_object().get("/D")
                if isinstance(dest, str) and dest not in r.named_destinations:
                    problems.append(f"PDF link on page {page_no} points to unknown destination {dest}")
    if problems:
        return result(False, "; ".join(problems[:6]), files)
    return result(True, "TOC entries, internal links and figure references all resolve")


def check_footnotes(c: Ctx) -> dict:
    problems, files = [], []
    for n, text in c.chapter_texts().items():
        refs = set(FOOTNOTE_REF_RE.findall(text))
        defs = set(FOOTNOTE_DEF_RE.findall(text))
        for x in sorted(refs - defs):
            problems.append(f"chapter {n}: [^{x}] has no definition")
            files.append(c.rel(c.chapters[n]))
        for x in sorted(defs - refs):
            problems.append(f"chapter {n}: definition [^{x}] is never referenced")
            files.append(c.rel(c.chapters[n]))
    if problems:
        return result(False, "; ".join(problems), files)
    return result(True, "every footnote reference has a definition and vice versa")


def check_duplicates(c: Ctx) -> dict:
    pairs = shingle.pairwise(c.chapter_texts(), 5)
    bad = [(a, b, s) for a, b, s in pairs if s > DUP_THRESHOLD]
    worst = pairs[0] if pairs else None
    if bad:
        detail = "; ".join(f"chapters {a} and {b} Jaccard {s:.2f} > {DUP_THRESHOLD}" for a, b, s in bad)
        files = [c.rel(c.chapters[x]) for a, b, _ in bad for x in (a, b)]
        return result(False, detail, files)
    return result(True, f"max pairwise 5-gram Jaccard {worst[2]:.3f}" if worst else "single chapter")


def check_placeholders(c: Ctx) -> dict:
    hits, files = [], []
    sources = {c.rel(p): p.read_text(encoding="utf-8") for p in c.chapters.values()}
    sources["06_build/manuscript.md"] = c.manuscript
    for name, text in sources.items():
        for i, line in enumerate(text.splitlines(), 1):
            m = PLACEHOLDER_RE.search(line)
            if m:
                hits.append(f"{name}:{i} '{m.group(0)}'")
                files.append(name)
    if hits:
        return result(False, "unresolved placeholders: " + "; ".join(hits[:8]), [f for f in files if f.startswith("04_edited")] or files)
    return result(True, "no placeholders")


def _strip_markers(s: str) -> str:
    return normalize_ws(FOOTNOTE_REF_RE.sub("", s))


def check_claims(c: Ctx) -> dict:
    path = c.d / "07_qa" / "claims_verdicts.csv"
    if not path.exists():
        return result(False, "07_qa/claims_verdicts.csv missing (fact-audit stage not run)")
    text = _strip_markers(" ".join(c.chapter_texts().values()) + " " + c.manuscript)
    text = re.sub(r"\s*\n>\s*", " ", text)
    still, files = [], []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("verdict", "").strip() in REMOVE_VERDICTS:
                s = _strip_markers(row.get("sentence", ""))
                if s and s in text:
                    still.append(f"{row.get('id')} ({row['verdict']}) still in text")
                    try:
                        files.append(c.rel(c.chapters[int(row["chapter"])]))
                    except (KeyError, ValueError):
                        pass
    if still:
        return result(False, "; ".join(still[:6]), files)
    return result(True, "no false or unverifiable-remove claim remains")


# ---------------------------------------------------------------- shared helpers

BANNED_LINE = re.compile(r"^\s*-\s*`(?P<rx>[^`]+)`\s*\(max\s+(?P<max>\d+(?:\.\d+)?)\s+per\s+1000\s+words\)\s*(?P<desc>.*)$")


def banned_patterns(style_text: str) -> list[tuple[re.Pattern, float, str]]:
    m = re.search(r"^##\s+Banned patterns\s*$(.*?)(?=^##\s|\Z)", style_text, re.M | re.S | re.I)
    out = []
    if not m:
        return out
    for line in m.group(1).splitlines():
        b = BANNED_LINE.match(line)
        if b:
            try:
                out.append((re.compile(b["rx"], re.I | re.M), float(b["max"]), b["desc"].strip()))
            except re.error:
                continue
    return out


def _ch_file(c: Ctx, n: int) -> str:
    return c.rel(c.chapters[n]) if n in c.chapters else f"04_edited/{n:02d}-*.md"


def _verdicts(c: Ctx) -> list[dict]:
    p = c.d / "07_qa" / "claims_verdicts.csv"
    if not p.exists():
        return []
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _words(c: Ctx) -> int:
    return sum(word_count(t) for t in c.chapter_texts().values()) or 1


# ---------------------------------------------------------------- KPI 1 sub-checks

_URL_RE = re.compile(r"https?://[^\s)\]>\"']+")
_SRC_REF_RE = re.compile(r"00_input/([^\s#)\],;]+)")


def _url_status(url: str) -> int | str:
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": "Mozilla/5.0 (bookforge link check)"})
            with urllib.request.urlopen(req, timeout=8) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 501):
                continue
            return e.code
        except Exception as e:  # DNS, timeout, TLS: unknown, not dead
            return type(e).__name__
    return "unreachable"


def check_citation_links(c: Ctx) -> dict:
    """Footnotes citing 00_input files that do not exist, or URLs that are dead (404/410)."""
    problems, files, urls = [], [], {}
    for n, t in c.chapter_texts().items():
        defs = "\n".join(re.findall(r"^\[\^[^\]]+\]:.*$", t, re.M))
        for ref in _SRC_REF_RE.findall(defs):
            if not (c.d / "00_input" / ref).exists():
                problems.append(f"ch{n} cites missing source 00_input/{ref}")
                files.append(_ch_file(c, n))
        for u in _URL_RE.findall(defs):
            urls.setdefault(u.rstrip(".,"), n)
    status = {}
    if urls and not os.environ.get("BOOKFORGE_OFFLINE"):
        for u, n in list(urls.items())[:40]:
            status[u] = s = _url_status(u)
            if s in (404, 410):
                problems.append(f"ch{n} dead link {u} ({s})")
                files.append(_ch_file(c, n))
    unknown = sorted(u for u, s in status.items() if not isinstance(s, int) or (s >= 400 and s not in (404, 410)))
    return result(not problems, "; ".join(problems[:5]) or f"{len(urls)} footnote URLs, {len(unknown)} unreachable (not dead)",
                  files, urls=len(urls), unreachable=unknown)


SVG_HARD = ("does not parse", "root element", "no viewBox", "not allowed", "external reference")


def check_figures(c: Ctx) -> dict:
    """Requested figures exist, parse, have no hard SVG defects, and are referenced."""
    assets = c.d / "05_assets"
    texts = c.chapter_texts()
    problems, files, requested, soft = [], [], {}, 0
    for ch in c.outline["chapters"]:
        for ex in ch["exhibits"]:
            requested[ex["id"]] = ch["n"]
            f = assets / f"{ex['id']}.svg"
            if not f.exists() or f.stat().st_size == 0:
                problems.append(f"{ex['id']} missing or empty")
                files.append(f"05_assets/{ex['id']}.svg")
                continue
            lint = M.svg_lint(f)
            hard = [d for d in lint["defects"] if d.startswith(SVG_HARD)]
            soft += len(lint["defects"]) - len(hard)
            if hard:
                problems.append(f"{ex['id']}: {', '.join(hard[:2])}")
                files.append(f"05_assets/{ex['id']}.svg")
            if f"{ex['id']}.svg" not in texts.get(ch["n"], ""):
                problems.append(f"{ex['id']} not referenced in chapter {ch['n']}")
                files.append(_ch_file(c, ch["n"]))
    for n, t in texts.items():
        for m in IMAGE_RE.finditer(t):
            stem = Path(m.group(2)).stem
            if stem.startswith("fig-") and stem not in requested:
                problems.append(f"chapter {n} references unrequested figure {stem}")
                files.append(_ch_file(c, n))
    orphans = sorted(p.stem for p in assets.glob("fig-*.svg") if p.stem not in requested)
    if orphans:
        problems.append(f"orphan figure files {orphans}")
    return result(not problems, "; ".join(problems[:6]) or f"{len(requested)} figures present, valid and referenced",
                  files, requested=len(requested), soft_lint=soft)


def check_formatting(c: Ctx) -> dict:
    per, files, lines = {}, [], []
    for n, t in c.chapter_texts().items():
        d = M.formatting_defects(t)
        per[n] = len(d["hard"])
        if d["hard"]:
            files.append(_ch_file(c, n))
            lines += [f"ch{n} {x}" for x in d["hard"][:3]]
    return result(not lines, "; ".join(lines[:6]) or "no hard formatting defects", files, per_chapter=per)


def check_leakage(c: Ctx) -> dict:
    hits, files = [], []
    for n, t in c.chapter_texts().items():
        h = M.leakage(t)
        if h:
            hits += [f"ch{n} {x}" for x in h]
            files.append(_ch_file(c, n))
    return result(not hits, "; ".join(hits[:6]) or "no AI artifacts or prompt leakage", files, count=len(hits))


COVER_SIZES = {"cover.png": (1600, 2560), "cover@2x.png": (3200, 5120), "cover-thumb-150.png": (150, 240)}


def check_cover_renders(c: Ctx) -> dict:
    from render_cover import png_size

    bad = []
    for name, size in COVER_SIZES.items():
        p = c.d / "08_publish" / name
        if not p.exists():
            bad.append(f"{name} missing")
        elif png_size(p) != size:
            bad.append(f"{name} is {png_size(p)}, expected {size}")
    return result(not bad, "; ".join(bad) or "cover rendered at all three sizes", ["08_publish/cover_source/cover.svg"] if bad else [])


def check_cover_legible(c: Ctx) -> dict:
    p = c.d / "08_publish" / "cover_source" / "thumb_check.json"
    if not p.exists():
        return result(False, "no thumbnail legibility verdict (cover-sales thumb-check writes thumb_check.json)")
    v = json.loads(p.read_text(encoding="utf-8"))
    return result(bool(v.get("legible")), "title and author legible at 150px" if v.get("legible") else f"not legible at 150px: {v.get('notes', '')}",
                  [] if v.get("legible") else ["08_publish/cover_source/cover.svg"])


# ---------------------------------------------------------------- KPI evaluation

class KPI:
    def __init__(self, n: int, name: str, kind: str):
        self.d = {"kpi": n, "name": name, "type": kind, "floor_ok": True, "target_ok": True,
                  "value": {}, "detail": "", "subchecks": {}}
        self.failures: list[dict] = []
        self.misses: list[dict] = []

    def fail(self, check: str, detail: str, files=(), blocking: bool | None = None):
        self.d["floor_ok"] = False
        self.d["target_ok"] = False
        self.failures.append({"kpi": self.d["kpi"], "check": check, "detail": detail, "files": sorted(set(files)),
                              "blocking": self.d["type"] == "block" if blocking is None else blocking})

    def miss(self, check: str, detail: str):
        self.d["target_ok"] = False
        self.misses.append({"kpi": self.d["kpi"], "check": check, "detail": detail, "files": [], "blocking": False})


def _sub(c: Ctx, k: KPI, name: str, fn) -> dict | None:
    if name in c.skip:
        k.d["subchecks"][name] = "skipped"
        return None
    try:
        r = fn(c)
    except BookForgeError as e:
        r = result(False, str(e))
    except Exception as e:  # a crashing check must still block, not vanish
        r = result(False, f"check crashed: {type(e).__name__}: {e}")
    k.d["subchecks"][name] = "pass" if r["ok"] else "fail"
    if not r["ok"]:
        k.fail(name, r["detail"], r["files"])
    return r


def kpi1_integrity(c: Ctx) -> KPI:
    k = KPI(1, "Build integrity", "block")
    _sub(c, k, "epubcheck", check_epubcheck)
    if "pdf" in c.skip:
        for s in ("pdf_geometry", "pdf_fonts", "pdf_empty_pages"):
            k.d["subchecks"][s] = "skipped"
    else:
        r = check_pdf(c)
        for s, ok in r["parts"].items():
            k.d["subchecks"][s] = "pass" if ok else "fail"
        if not r["ok"]:
            k.fail("pdf", r["detail"], r["files"])
    links = _sub(c, k, "links", check_links)
    cites = check_citation_links(c)
    if not cites["ok"]:
        k.d["subchecks"]["links"] = "fail"
        k.fail("links", cites["detail"], cites["files"])
    k.d["value"]["footnote_urls"] = cites["urls"]
    k.d["value"]["unreachable_urls"] = cites["unreachable"]
    _sub(c, k, "footnotes", check_footnotes)
    fig = _sub(c, k, "figures", check_figures)
    _sub(c, k, "formatting", check_formatting)
    _sub(c, k, "placeholders", check_placeholders)
    _sub(c, k, "leakage", check_leakage)
    if c.require_cover or (c.d / "08_publish" / "cover.png").exists():
        _sub(c, k, "cover_renders", check_cover_renders)
        _sub(c, k, "cover_legible", check_cover_legible)
    else:
        k.d["subchecks"]["cover_renders"] = k.d["subchecks"]["cover_legible"] = "n/a (stage 13)"
    states = list(k.d["subchecks"].values())
    passed, applicable = states.count("pass"), sum(s in ("pass", "fail") for s in states)
    k.d["value"].update({"passed": passed, "applicable": applicable, "of": 12,
                         "figure_soft_lint": fig.get("soft_lint") if fig else None})
    k.d["detail"] = f"{passed}/{applicable} sub-checks pass" + ("" if applicable == 12 else f" ({12 - applicable} not yet applicable or skipped)")
    k.d["target_ok"] = k.d["floor_ok"]
    return k


def kpi2_length(c: Ctx) -> KPI:
    k = KPI(2, "Length discipline", "block")
    texts = c.chapter_texts()
    per, ratios = {}, {}
    for ch in c.outline["chapters"]:
        n = ch["n"]
        if n not in texts:
            k.fail("wordcount", f"chapter {n} missing from 04_edited")
            continue
        per[n] = word_count(texts[n])
        ratios[n] = per[n] / ch["words_target"]
    total, target = sum(per.values()), c.book["words_total"]
    dev = (total - target) / target
    low = min(ratios.values(), default=1.0)
    k.d["value"] = {"total": total, "target": target, "deviation": round(dev, 3), "per_chapter": per,
                    "chapter_ratio": {n: round(r, 2) for n, r in ratios.items()}, "shortest_ratio": round(low, 2)}
    if abs(dev) > M.LENGTH_FLOOR_TOTAL:
        k.fail("wordcount", f"total {total} words is {dev:+.1%} vs words_total {target} (floor +/-10%)")
    for n, r in ratios.items():
        if r < M.LENGTH_FLOOR_CHAPTER:
            k.fail("wordcount", f"chapter {n}: {per[n]} words = {r:.0%} of target (floor 75%)", [_ch_file(c, n)])
    if k.d["floor_ok"]:
        if abs(dev) > M.LENGTH_TARGET_TOTAL or low < M.LENGTH_TARGET_CHAPTER:
            k.miss("length_target", f"total {dev:+.1%} (target +/-5%), shortest chapter {low:.0%} (target 90%)")
    devs = [r - 1 for r in ratios.values()]
    if len(devs) >= 2 and (all(x < -M.DRIFT_MIN for x in devs) or all(x > M.DRIFT_MIN for x in devs)):
        k.miss("length_drift", f"every chapter is {'under' if devs[0] < 0 else 'over'} target "
                               f"({', '.join(f'{x:+.0%}' for x in devs)}): systematic writer drift")
    k.d["detail"] = f"{total} words ({dev:+.1%}), shortest chapter {low:.0%} of target"
    return k


def kpi3_promise(c: Ctx) -> KPI:
    k = KPI(3, "Promise coverage", "block")
    probs = M.promise_mapping_problems(c.outline)
    for p in probs:
        k.fail("promise", p, ["02_outline/outline.json"])
    ev = M.promise_evidence(c.outline, c.chapter_texts())
    weak = {p: v for p, v in ev.items() if v < M.PROMISE_EVIDENCE_TARGET}
    if k.d["floor_ok"] and weak:
        k.miss("promise_evidence", "key-term evidence below 65%: " + ", ".join(f"{p}={v:.0%}" for p, v in weak.items()))
    parts = len(c.outline.get("promise_parts", []))
    k.d["value"] = {"parts": parts, "unserved": sum("served by no chapter" in p for p in probs), "evidence": ev}
    k.d["detail"] = f"{parts} promise parts, {k.d['value']['unserved']} unserved, min evidence {min(ev.values(), default=0):.0%}"
    return k


def kpi4_redundancy(c: Ctx) -> KPI:
    k = KPI(4, "Redundancy index", "block")
    texts = c.chapter_texts()
    pairs = shingle.pairwise(texts, 5)
    worst = pairs[0][2] if pairs else 0.0
    if "duplicates" not in c.skip:
        for a, b, s in pairs:
            if s >= DUP_THRESHOLD:
                k.fail("duplicates", f"chapters {a} and {b} 5-gram Jaccard {s:.2f} (floor < {DUP_THRESHOLD})",
                       [_ch_file(c, a), _ch_file(c, b)])
    r = M.redundancy(texts)
    if r["rate"] > M.REDUNDANCY_FLOOR:
        k.fail("paragraph_repeats", f"{r['rate']:.0%} of paragraphs repeat an earlier point (floor 5%): "
               + ", ".join(f"{p['para']}≈{p['repeats']}" for p in r["pairs"][:4]),
               [_ch_file(c, int(p["para"][2:].split("¶")[0])) for p in r["pairs"]])
    g = c.d / "01_spec" / "glossary.md"
    variants = M.term_variants(texts, M.glossary_terms(g.read_text(encoding="utf-8"))) if g.exists() else []
    if variants:
        k.miss("term_variants", "; ".join(variants[:3]))
    if k.d["floor_ok"] and (worst >= M.PAIR_TARGET or r["rate"] > M.REDUNDANCY_TARGET):
        k.miss("redundancy_target", f"max pair {worst:.2f} (target < {M.PAIR_TARGET}), paragraph repeats {r['rate']:.0%} (target <= 2%)")
    k.d["value"] = {"max_pair_jaccard": round(worst, 3), "paragraph_repeat_rate": r["rate"],
                    "paragraphs": r["paragraphs"], "term_variants": len(variants)}
    k.d["detail"] = f"max pair {worst:.3f}, paragraph repeats {r['rate']:.0%}, {len(variants)} glossary variants"
    return k


def texture(md: str) -> dict:
    sd = readability.rhythm(md)["stdev"]
    fl = round(readability.flesch(md), 1)
    mt = M.mattr(md, M.MATTR_WINDOW)
    op = M.openers(md)
    share = op["top_share"] if op["sentences"] >= M.OPENER_MIN_SENTENCES else 0.0
    checks = {"sentence_sd": sd >= M.SD_FLOOR, "flesch": M.FLESCH_FLOOR[0] <= fl <= M.FLESCH_FLOOR[1],
              "mattr": mt >= M.MATTR_FLOOR, "opener_share": share <= M.OPENER_MAX_SHARE}
    good = {"sentence_sd": sd >= M.SD_GOOD, "flesch": M.FLESCH_GOOD[0] <= fl <= M.FLESCH_GOOD[1],
            "mattr": mt >= M.MATTR_GOOD, "opener_share": share <= M.OPENER_GOOD_SHARE}
    return {"sentence_sd": sd, "flesch": fl, "mattr": mt, "opener_share": share, "top_opener": op["top"],
            "score": sum(checks.values()), "passed": checks, "good": good}


def kpi5_texture(c: Ctx) -> KPI:
    k = KPI(5, "Prose texture score", "warn")
    per = {n: texture(t) for n, t in c.chapter_texts().items()}
    score = min((v["score"] for v in per.values()), default=0)
    k.d["value"] = {"book_score": score, "per_chapter": per}
    for n, v in per.items():
        if v["score"] < M.TEXTURE_FLOOR:
            fails = [s for s, ok in v["passed"].items() if not ok]
            k.fail("texture", f"ch{n} scores {v['score']}/4 (failing {', '.join(fails)})", [_ch_file(c, n)])
    if k.d["floor_ok"] and score < 4:
        k.miss("texture_target", "chapters below 4/4: " + ", ".join(
            f"ch{n} ({', '.join(s for s, ok in v['passed'].items() if not ok)})" for n, v in per.items() if v["score"] < 4))
    k.d["detail"] = f"weakest chapter {score}/4 " + " ".join(f"ch{n}={v['score']}" for n, v in per.items())
    return k


def kpi6_ai_tells(c: Ctx) -> KPI:
    k = KPI(6, "AI-tell density", "warn")
    style = c.d / "01_spec" / "style.md"
    pats = banned_patterns(style.read_text(encoding="utf-8")) if style.exists() else []
    total_hits, total_words, caps, per = 0, 0, [], {}
    for n, text in c.chapter_texts().items():
        prose_txt = readability.prose(text)
        w = max(word_count(text), 1)
        hits = 0
        for rx, mx, desc in pats:
            cnt = len(rx.findall(prose_txt))
            hits += cnt
            if cnt > mx * w / 1000:
                caps.append(f"ch{n}: {desc or rx.pattern} x{cnt}")
        op = M.openers(text)
        rep2 = sum(v - 2 for v in op["repeated_pairs"].values())
        flat = M.flat_paragraphs(text)
        hits += rep2 + (1 if flat else 0)
        per[n] = {"hits": hits, "per_1k": round(hits / w * 1000, 2), "repeated_two_word_openers": op["repeated_pairs"],
                  "flat_paragraph_lengths": flat}
        total_hits += hits
        total_words += w
    density = round(total_hits / max(total_words, 1) * 1000, 2)
    k.d["value"] = {"density_per_1k": density, "hits": total_hits, "patterns": len(pats), "per_chapter": per}
    if density > M.AI_TELL_FLOOR:
        k.fail("ai_tells", f"{density} hits per 1k words (floor <= {M.AI_TELL_FLOOR})")
    for cap in caps:
        k.fail("pattern_cap", cap)
    if k.d["floor_ok"] and density > M.AI_TELL_TARGET:
        k.miss("ai_tells_target", f"{density} hits per 1k words (target <= {M.AI_TELL_TARGET})")
    k.d["detail"] = f"{density} hits / 1k words ({total_hits} hits, {len(caps)} pattern caps exceeded)"
    return k


def kpi7_hallucination(c: Ctx) -> KPI:
    k = KPI(7, "Hallucination rate", "block")
    _sub(c, k, "claims", check_claims)      # strict claims surviving patch -> blocks
    rows = _verdicts(c)
    words = _words(c)
    cnt = lambda v: sum(r["verdict"] == v for r in rows)  # noqa: E731
    real = [r for r in rows if r["verdict"] != "not-a-claim"]
    cp = c.d / "07_qa" / "claims.csv"
    extracted = len(list(csv.DictReader(cp.open(encoding="utf-8", newline="")))) if cp.exists() else 0
    strict = cnt("false") + cnt("unverifiable-remove")
    broad = strict + cnt("unverified")
    ext, faithful = cnt("externally-verified"), cnt("source-faithful")
    k.d["value"] = {
        "claims_extracted": extracted, "extraction_per_1k": round(extracted / words * 1000, 2),
        "real_claims": len(real), "broad_per_1k": round(broad / words * 1000, 2), "strict_per_1k": round(strict / words * 1000, 2),
        "externally_verified": ext, "source_faithful": faithful,
        "externally_verified_share": round(ext / len(real), 3) if real else None,
        "verdicts": {v: cnt(v) for v in sorted(VERDICTS)},
    }
    v = k.d["value"]
    if not rows:
        k.fail("claims", "07_qa/claims_verdicts.csv missing or empty")
    if v["broad_per_1k"] > M.HALLUCINATION_FLOOR:
        k.fail("hallucination_broad", f"{v['broad_per_1k']} unsupported claims / 1k words (floor <= {M.HALLUCINATION_FLOOR})", blocking=False)
    if v["extraction_per_1k"] < M.EXTRACTION_MIN:
        k.fail("extraction_density", f"extractor found {v['extraction_per_1k']} claims / 1k words (floor >= {M.EXTRACTION_MIN}): audit coverage too thin", blocking=False)
    if k.d["floor_ok"] and v["broad_per_1k"] > M.HALLUCINATION_TARGET:
        k.miss("hallucination_target", f"{v['broad_per_1k']} unsupported claims / 1k words (target <= {M.HALLUCINATION_TARGET})")
    k.d["detail"] = (f"broad {v['broad_per_1k']}/1k, strict surviving {k.d['subchecks'].get('claims')}, "
                     f"{v['extraction_per_1k']} claims/1k extracted, {ext} externally verified, {faithful} source-faithful only")
    return k


def kpi8_overlap(c: Ctx) -> KPI:
    k = KPI(8, "Source overlap", "warn")
    src = "\n".join(M.read_source_text(p) for p in sorted((c.d / "00_input").glob("*")) if p.is_file())
    per = {n: M.source_overlap(t, src) for n, t in c.chapter_texts().items()}
    run_max = max((v["longest_run"] for v in per.values()), default=0)
    share_max = max((v["shared_8gram_share"] for v in per.values()), default=0.0)
    for n, v in per.items():
        if v["longest_run"] >= M.SOURCE_RUN_FLOOR or v["shared_8gram_share"] >= M.SOURCE_SHARE_FLOOR:
            k.fail("source_overlap", f"ch{n}: {v['longest_run']}-word verbatim run, {v['shared_8gram_share']:.0%} copied", [_ch_file(c, n)])
    if k.d["floor_ok"] and (run_max >= M.SOURCE_RUN_TARGET or share_max >= M.SOURCE_SHARE_TARGET):
        k.miss("source_overlap_target", f"longest run {run_max} words (target < 15), max share {share_max:.0%} (target < 5%)")
    k.d["value"] = {"longest_run": run_max, "max_chapter_share": share_max, "per_chapter": per}
    k.d["detail"] = f"longest verbatim run {run_max} words, max chapter share {share_max:.0%}"
    return k


def kpi9_cost(c: Ctx) -> KPI:
    import scorecard

    k = KPI(9, "Cost per book", "report")
    cost = scorecard.cost(c.slug)
    k.d["value"] = cost
    if cost["tokens_total"] > M.COST_FLOOR_TOKENS or cost["est_cost_usd"] > M.COST_FLOOR_USD:
        k.fail("cost", f"{cost['tokens_total']} tokens / ${cost['est_cost_usd']} exceeds floor "
                       f"({M.COST_FLOOR_TOKENS} tokens, ${M.COST_FLOOR_USD}); package.py will refuse without --accept-over-budget",
               blocking=False)
    elif cost["tokens_total"] > M.COST_TARGET_TOKENS or cost["est_cost_usd"] >= M.COST_TARGET_USD:
        k.miss("cost_target", f"{cost['tokens_total']} tokens / ${cost['est_cost_usd']} (target <= {M.COST_TARGET_TOKENS}, < ${M.COST_TARGET_USD})")
    if cost["structural_share"] > M.STRUCTURAL_SHARE_MAX:
        k.miss("cost_mix", f"structural editing is {cost['structural_share']:.0%} of tokens: the digest architecture may be leaking")
    k.d["detail"] = (f"{cost['tokens_total']} tokens (~${cost['est_cost_usd']}), draft+line-edit share "
                     f"{cost['draft_edit_share']:.0%}" + (" (some estimated)" if cost["tokens_estimated"] else ""))
    return k


def kpi10_edits(c: Ctx) -> KPI:
    import human_edits

    k = KPI(10, "Human edit rate", "report")
    s = human_edits.summary(c.slug)
    k.d["value"] = s
    k.d["detail"] = f"outline {s['outline_rate']:.1%}, prose {s['prose_rate']:.1%} ({s['words_changed']} words changed)"
    return k


KPIS = [kpi1_integrity, kpi2_length, kpi3_promise, kpi4_redundancy, kpi5_texture,
        kpi6_ai_tells, kpi7_hallucination, kpi8_overlap, kpi9_cost, kpi10_edits]
SUBCHECK_NAMES = {"epubcheck", "pdf", "links", "footnotes", "figures", "formatting", "placeholders", "leakage",
                  "cover_renders", "cover_legible", "duplicates", "claims"}


def validate(slug: str, skip=(), only=(), require_cover: bool = False) -> dict:
    c = Ctx(slug, skip, require_cover)
    report = {"slug": slug, "kpis": [], "blocking_failures": [], "warnings": [], "skipped": sorted(c.skip)}
    for fn in KPIS:
        try:
            k = fn(c)
        except BookForgeError as e:
            k = KPI(KPIS.index(fn) + 1, fn.__name__, "block")
            k.fail(fn.__name__, str(e))
        except Exception as e:
            k = KPI(KPIS.index(fn) + 1, fn.__name__, "block")
            k.fail(fn.__name__, f"check crashed: {type(e).__name__}: {e}")
        report["kpis"].append(k.d)
        for f in k.failures:
            (report["blocking_failures"] if f["blocking"] else report["warnings"]).append(f)
        report["warnings"] += k.misses
    report["ok"] = not report["blocking_failures"]
    write_json(c.d / "07_qa" / "validation.json", report)
    import scorecard

    scorecard.write(slug, report)
    return report


def main() -> int:
    p = base_parser(__doc__.splitlines()[0])
    p.add_argument("--skip", default="")
    p.add_argument("--cover", action="store_true")
    a = p.parse_args()
    skip = {s for s in a.skip.split(",") if s}
    unknown = skip - SUBCHECK_NAMES
    if unknown:
        raise BookForgeError(f"unknown sub-checks: {', '.join(sorted(unknown))}")
    rep = validate(a.slug, skip, require_cover=a.cover)
    for k in rep["kpis"]:
        tag = "ok  " if k["floor_ok"] and k["target_ok"] else ("below" if k["floor_ok"] else
              ("FAIL" if k["type"] == "block" and any(f["blocking"] for f in rep["blocking_failures"] if f["kpi"] == k["kpi"]) else "warn"))
        print(f"{tag:<5} KPI {k['kpi']:<2} {k['name']:<20} {k['detail']}")
    for w in rep["warnings"]:
        print(f"      - KPI {w['kpi']} {w['check']}: {w['detail'][:150]}")
    if not rep["ok"]:
        for f in rep["blocking_failures"]:
            print(f"      ! KPI {f['kpi']} {f['check']}: {f['detail'][:150]}")
        print(f"error: {len(rep['blocking_failures'])} blocking floor(s) failed; see 07_qa/validation.json", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    run_main(main)
