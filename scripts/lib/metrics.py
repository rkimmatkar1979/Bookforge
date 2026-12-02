"""Deterministic quality metrics used by validate.py, check.py and gate.py (stdlib only).

Every function takes plain text / parsed data and returns numbers or issue lists, so each
can be tested on its own. Thresholds are module constants: tune them here.
"""
from __future__ import annotations

import math
import re
import statistics
import xml.etree.ElementTree as ET
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from .common import FOOTNOTE_REF_RE, IMAGE_RE, LINK_RE, strip_markdown

# ---------------------------------------------------------------- KPI thresholds (KPIS.md)
# KPI 2 Length discipline
LENGTH_FLOOR_TOTAL, LENGTH_TARGET_TOTAL = 0.10, 0.05
LENGTH_FLOOR_CHAPTER, LENGTH_TARGET_CHAPTER = 0.75, 0.90
DRIFT_MIN = 0.03                 # every chapter off target in the same direction by > 3% = drift
# KPI 3 Promise coverage
PROMISE_EVIDENCE_TARGET = 0.65
# KPI 4 Redundancy index (chapter-pair floor 0.18 lives in validate.DUP_THRESHOLD)
PAIR_TARGET = 0.10
REDUNDANCY_FLOOR, REDUNDANCY_TARGET = 0.05, 0.02
REDUNDANCY_COSINE = 0.55         # paragraph pair this similar = same point restated
REDUNDANCY_MIN_WORDS = 40
# KPI 5 Prose texture (score out of 4 per chapter; book score = weakest chapter)
TEXTURE_FLOOR = 3
SD_FLOOR, SD_GOOD = 6.0, 8.0
FLESCH_FLOOR, FLESCH_GOOD = (50.0, 70.0), (55.0, 65.0)
MATTR_WINDOW = 100               # thresholds below are calibrated for a 100-word window
MATTR_FLOOR, MATTR_GOOD = 0.70, 0.75
OPENER_MAX_SHARE, OPENER_GOOD_SHARE = 0.20, 0.15
OPENER_MIN_SENTENCES = 15
OPENER_MAX_RUN = 2               # same first word on 3+ consecutive sentences is flagged
# KPI 6 AI-tell density
AI_TELL_FLOOR, AI_TELL_TARGET = 2.0, 0.5
PARA_FLAT_CV = 0.30              # paragraph-length coefficient of variation below this = flat
# KPI 7 Hallucination rate
HALLUCINATION_FLOOR, HALLUCINATION_TARGET = 2.0, 1.0
EXTRACTION_MIN = 3.0
VERDICTS = {"externally-verified", "source-faithful", "unverified", "needs-hedge", "false",
            "unverifiable-remove", "not-a-claim"}
# KPI 8 Source overlap
SOURCE_SHINGLE = 8
SOURCE_RUN_FLOOR, SOURCE_RUN_TARGET = 25, 15
SOURCE_SHARE_FLOOR, SOURCE_SHARE_TARGET = 0.10, 0.05
# KPI 9 Cost per book
COST_FLOOR_TOKENS, COST_TARGET_TOKENS = 700_000, 450_000
COST_FLOOR_USD, COST_TARGET_USD = 10.0, 5.0
STRUCTURAL_SHARE_MAX = 0.10
# KPI 1 figure lint
SVG_MIN_FONT_PX = 13.0
SVG_MAX_ACCENTS = 1

STOPWORDS = set("""a about above after again against all am an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have
having he her here hers herself him himself his how i if in into is it its itself just me more most my myself
no nor not now of off on once only or other our ours ourselves out over own same she should so some such than
that the their theirs them themselves then there these they this those through to too under until up very was
we were what when where which while who whom why will with would you your yours yourself yourselves also
can't don't won't it's you're they're one two three may might must shall each every much many get got make
made like just even still yet back way thing things""".split())

_WORD = re.compile(r"[a-z][a-z'’-]+")


# ---------------------------------------------------------------- text helpers

def prose(md: str) -> str:
    """Body prose: no headings, footnote definitions, figures, raw blocks or markup."""
    md = re.sub(r"^\[\^[^\]]+\]:.*$", "", md, flags=re.M)
    md = re.sub(r"^#.*$", "", md, flags=re.M)
    return strip_markdown(md)


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def stem(w: str) -> str:
    w = w.replace("’", "'").strip("'-")
    for suf in ("ing", "edly", "ed", "ies", "es", "s", "ly"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def content_terms(text: str) -> list[str]:
    return [stem(w) for w in words(text) if w not in STOPWORDS and len(w) > 2]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])[\"”’)]*\s+", prose(text)) if len(s.strip().split()) > 1]


def paragraphs(md: str) -> list[str]:
    md = re.sub(r"```.*?```", "", md, flags=re.S)
    out = []
    for block in re.split(r"\n\s*\n", md):
        b = block.strip()
        if not b or b.startswith(("#", "![", "[^", "|", ":::")):
            continue
        out.append(re.sub(r"\s+", " ", strip_markdown(b)).strip())
    return out


# ---------------------------------------------------------------- TF-IDF

def tfidf(docs: dict) -> dict:
    """{key: text} -> {key: {term: weight}} (L2-normalised)."""
    toks = {k: Counter(content_terms(v)) for k, v in docs.items()}
    n = len(toks)
    df = Counter(t for c in toks.values() for t in c)
    vecs = {}
    for k, c in toks.items():
        v = {t: (1 + math.log(f)) * math.log((1 + n) / (1 + df[t]) + 1) for t, f in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs[k] = {t: x / norm for t, x in v.items()}
    return vecs


def cosine(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())


# ---------------------------------------------------------------- 4.4 openers

def openers(md: str) -> dict:
    sents = sentences(md)
    firsts = [w[0] if (w := words(s)) else "" for s in sents]
    firsts = [f for f in firsts if f]
    if not firsts:
        return {"sentences": 0, "top": None, "top_share": 0.0, "max_run": 0, "repeated_pairs": {}}
    top, count = Counter(firsts).most_common(1)[0]
    run = best = 1
    for a, b in zip(firsts, firsts[1:]):
        run = run + 1 if a == b else 1
        best = max(best, run)
    pairs = Counter(" ".join(words(s)[:2]) for s in sents if len(words(s)) >= 2)
    rep = {p: c for p, c in pairs.most_common(5) if c >= 3}
    return {"sentences": len(firsts), "top": top, "top_share": round(count / len(firsts), 3),
            "max_run": best, "repeated_pairs": rep}


def flat_paragraphs(md: str) -> bool:
    """KPI 6: paragraph lengths too uniform (coefficient of variation < PARA_FLAT_CV)."""
    lens = [len(p.split()) for p in paragraphs(md)]
    if len(lens) < 4:
        return False
    mean = statistics.mean(lens)
    return mean > 0 and statistics.pstdev(lens) / mean < PARA_FLAT_CV


def opener_issue(m: dict) -> str | None:
    probs = []
    if m["sentences"] >= OPENER_MIN_SENTENCES and m["top_share"] > OPENER_MAX_SHARE:
        probs.append(f"'{m['top']}' starts {m['top_share']:.0%} of sentences")
    if m["max_run"] > OPENER_MAX_RUN:
        probs.append(f"{m['max_run']} sentences in a row share an opener")
    return "; ".join(probs) or None


# ---------------------------------------------------------------- 4.5 lexical diversity

def mattr(md: str, window: int = MATTR_WINDOW) -> float:
    w = words(prose(md))
    if not w:
        return 0.0
    if len(w) <= window:
        return round(len(set(w)) / len(w), 3)
    counts = Counter(w[:window])
    total = len(counts)
    for i in range(window, len(w)):
        out, inn = w[i - window], w[i]
        counts[out] -= 1
        if counts[out] == 0:
            del counts[out]
        counts[inn] += 1
        total += len(counts)
    return round(total / (len(w) - window + 1) / window, 3)


# ---------------------------------------------------------------- 4.6 section redundancy

def redundancy(chapters: dict[int, str]) -> dict:
    paras = []
    for n in sorted(chapters):
        for i, p in enumerate(paragraphs(chapters[n])):
            if len(p.split()) >= REDUNDANCY_MIN_WORDS:
                paras.append(((n, i), p))
    vecs = tfidf({k: p for k, p in paras})
    keys = [k for k, _ in paras]
    hits = []
    for j in range(1, len(keys)):
        best, at = 0.0, None
        for i in range(j):
            c = cosine(vecs[keys[i]], vecs[keys[j]])
            if c > best:
                best, at = c, keys[i]
        if best >= REDUNDANCY_COSINE:
            hits.append({"para": f"ch{keys[j][0]}¶{keys[j][1] + 1}", "repeats": f"ch{at[0]}¶{at[1] + 1}", "cosine": round(best, 2)})
    rate = len(hits) / len(keys) if keys else 0.0
    return {"paragraphs": len(keys), "redundant": len(hits), "rate": round(rate, 3), "pairs": hits[:10]}


# ---------------------------------------------------------------- 2.4 / 2.5 promise

def promise_mapping_problems(outline: dict) -> list[str]:
    parts = {p["id"] for p in outline.get("promise_parts", [])}
    probs = []
    ids = [p["id"] for p in outline.get("promise_parts", [])]
    if len(ids) != len(set(ids)):
        probs.append("duplicate promise_parts ids")
    served = set()
    for c in outline["chapters"]:
        bad = [s for s in c.get("serves", []) if s not in parts]
        if bad:
            probs.append(f"chapter {c['n']} serves unknown promise parts {bad}")
        if not c.get("serves"):
            probs.append(f"chapter {c['n']} serves no part of the promise")
        served |= set(c.get("serves", []))
    for p in outline.get("promise_parts", []):
        if p["id"] not in served:
            probs.append(f"promise part {p['id']} '{p['text']}' is served by no chapter")
    if not any(c["pays_off_promise"] for c in outline["chapters"]):
        probs.append("no chapter has pays_off_promise: true")
    return probs


def promise_evidence(outline: dict, chapters: dict[int, str]) -> dict:
    out = {}
    for p in outline.get("promise_parts", []):
        terms = set(content_terms(p["text"]))
        body = set()
        for c in outline["chapters"]:
            if p["id"] in c.get("serves", []) and c["n"] in chapters:
                body |= set(content_terms(prose(chapters[c["n"]])))
        out[p["id"]] = round(len(terms & body) / len(terms), 2) if terms else 1.0
    return out


# ---------------------------------------------------------------- 3.5 source overlap

def source_overlap(chapter: str, source_text: str) -> dict:
    cw = words(prose(chapter))
    sw = words(source_text)
    if len(cw) < SOURCE_SHINGLE or len(sw) < SOURCE_SHINGLE:
        return {"shared_8gram_share": 0.0, "longest_run": 0}
    k = SOURCE_SHINGLE
    src = {tuple(sw[i:i + k]) for i in range(len(sw) - k + 1)}
    hit = [tuple(cw[i:i + k]) in src for i in range(len(cw) - k + 1)]
    longest = run = 0
    for h in hit:
        run = run + 1 if h else 0
        longest = max(longest, run)
    return {"shared_8gram_share": round(sum(hit) / len(hit), 3), "longest_run": (longest + k - 1) if longest else 0}


def read_source_text(path: Path) -> str:
    """Text of a source file in 00_input (md/txt/pdf/docx); '' if unreadable."""
    suf = path.suffix.lower()
    try:
        if suf in (".md", ".txt", ".csv", ".html", ".htm"):
            return path.read_text(encoding="utf-8", errors="replace")
        if suf == ".pdf":
            from pypdf import PdfReader

            return "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)
        if suf == ".docx":
            import zipfile

            return re.sub(r"<[^>]+>", " ", zipfile.ZipFile(path).read("word/document.xml").decode("utf-8", "replace"))
    except Exception:
        return ""
    return ""


# ---------------------------------------------------------------- 4.9 leakage

LEAKAGE_PATTERNS = [
    (r"\bas an ai\b|\bas a language model\b|\bi am an ai\b", "AI self-reference"),
    (r"^(sure|certainly|absolutely|of course)[,!.]", "chat reply opener"),
    (r"\bhere(?:'s| is) (?:the|a|your) (?:revised |edited |draft |final )?(?:chapter|draft|section|text|version)\b", "assistant hand-off"),
    (r"\b(?:i hope this helps|let me know if|feel free to (?:ask|reach)|happy to help)\b", "conversational filler"),
    (r"\bin this chapter,? (?:we|i) will (?:explore|delve|discuss)\b", "stock chapter preamble"),
    (r"<\/?bookforge-prefix>|\boutput contract\b|\bwords_target\b|\bmust_not_repeat\b|\bdirectives?\.json\b|\bbrief\b.{0,20}\bsays\b", "prompt / pipeline text"),
    (r"\[(?:citation needed|source|placeholder|example)\]|\(\s*source:\s*x\s*\)|\bxx+\b", "unfilled slot"),
    (r"^(?:note|editor'?s note|author'?s note) to (?:self|editor)\b", "internal note"),
    (r"\bword count\b|\b\d{3,5} words?\b(?= (?:target|limit|chapter))", "word-count talk"),
]
_LEAK = [(re.compile(p, re.I | re.M), why) for p, why in LEAKAGE_PATTERNS]


def leakage(md: str) -> list[str]:
    hits = []
    body = re.sub(r"^\[\^[^\]]+\]:.*$", "", md, flags=re.M)
    for i, line in enumerate(body.splitlines(), 1):
        for rx, why in _LEAK:
            m = rx.search(line)
            if m:
                hits.append(f"line {i}: {why} '{m.group(0)[:40]}'")
    return hits


# ---------------------------------------------------------------- 1.7 formatting

def formatting_defects(md: str) -> dict:
    hard, soft = [], []
    lines = md.splitlines()
    in_code = False
    h1 = 0
    last_level = 1
    for i, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^(#{1,6})(\s*)(.*)$", line)
        if m:
            level = len(m.group(1))
            if not m.group(2):
                hard.append(f"line {i}: heading without space after #")
            if not m.group(3).strip():
                hard.append(f"line {i}: empty heading")
            if level == 1:
                h1 += 1
            elif level > last_level + 1:
                hard.append(f"line {i}: heading jumps from H{last_level} to H{level}")
            last_level = level
        if re.search(r"</?(?:div|span|p|br|b|i|em|strong|a|img|table|font|center|sup|sub)\b[^>]*>", line, re.I):
            hard.append(f"line {i}: raw HTML")
        if re.match(r"^\s*\*\*[^*]{2,40}:?\*\*:?\s*$", line) or re.match(r"^\s*\*\*[^*]{2,30}:\*\*\s+\S", line):
            soft.append(f"line {i}: bold-label pseudo-heading")
        for mm in LINK_RE.finditer(line):
            if not mm.group(2).strip() or mm.group(2) == "#":
                hard.append(f"line {i}: link with empty target")
        if "](" in line and not (LINK_RE.search(line) or IMAGE_RE.search(line)):
            hard.append(f"line {i}: malformed link")
        stripped = re.sub(r"`[^`]*`", "", line)
        if not re.match(r"^\s*([-*])\s", stripped) and stripped.count("**") % 2:
            soft.append(f"line {i}: unbalanced bold")
        if re.search(r"\s{2,}\S", line.strip()) and not line.startswith(("|", " ")):
            soft.append(f"line {i}: repeated spaces")
    if h1 != 1:
        hard.append(f"{h1} H1 headings (expected exactly 1)")
    # tables: every row in a block must have the same number of cells
    block: list[tuple[int, int]] = []
    for i, line in enumerate(lines + [""], 1):
        if line.strip().startswith("|"):
            block.append((i, line.strip().strip("|").count("|") + 1))
        else:
            if block and len({c for _, c in block}) > 1:
                hard.append(f"line {block[0][0]}: table rows have differing cell counts")
            block = []
    return {"hard": hard, "soft": soft}


# ---------------------------------------------------------------- 2.9 / 5.3 / 5.4 figures

_SVG = "{http://www.w3.org/2000/svg}"
_GREY = re.compile(r"^#?(?:([0-9a-f])\1\1|([0-9a-f]{2})\2\2)$|^(?:black|white|none|transparent|currentcolor|gray|grey)$", re.I)


def _px(v: str | None) -> float | None:
    if not v:
        return None
    m = re.match(r"\s*([\d.]+)\s*(px|pt)?", v)
    if not m:
        return None
    x = float(m.group(1))
    return x * 4 / 3 if m.group(2) == "pt" else x


def svg_lint(path: Path) -> dict:
    """Parse one SVG. Returns {ok_parse, defects[], fonts{}, accents{}}."""
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as e:
        return {"ok_parse": False, "defects": [f"does not parse: {e}"], "fonts": set(), "accents": set()}
    defects, fonts, accents = [], set(), set()
    if root.tag not in (f"{_SVG}svg", "svg"):
        defects.append("root element is not <svg>")
    if not root.get("viewBox"):
        defects.append("no viewBox")
    if root.find(f"{_SVG}title") is None and root.find("title") is None:
        defects.append("no <title>")
    def walk(el, size_in: float | None, font_in: str | None) -> None:
        tag = el.tag.replace(_SVG, "")
        style = {k.strip(): v.strip() for k, v in
                 (kv.split(":", 1) for kv in (el.get("style") or "").split(";") if ":" in kv)}
        if tag in ("image", "foreignObject", "script"):
            defects.append(f"<{tag}> not allowed")
        for attr in ("href", "{http://www.w3.org/1999/xlink}href"):
            ref = el.get(attr)
            if ref and not ref.startswith("#"):
                defects.append(f"external reference {ref[:40]}")
        fam = el.get("font-family") or style.get("font-family")
        font = fam.split(",")[0].strip().strip("'\"") if fam else font_in
        size = _px(el.get("font-size") or style.get("font-size")) or size_in
        if tag == "text":
            fonts.add(font or "(default)")
            if size is not None and size < SVG_MIN_FONT_PX:
                defects.append(f"text at {size:.0f}px (< {SVG_MIN_FONT_PX:.0f}px)")
        for a in ("fill", "stroke"):
            c = (el.get(a) or style.get(a) or "").strip().lower()
            if c and not c.startswith("url(") and not _GREY.match(c):
                accents.add(c)
        for child in el:
            walk(child, size, font)

    walk(root, None, None)
    if len(accents) > SVG_MAX_ACCENTS:
        defects.append(f"{len(accents)} accent colours (max {SVG_MAX_ACCENTS})")
    return {"ok_parse": True, "defects": sorted(set(defects)), "fonts": fonts, "accents": accents}


# ---------------------------------------------------------------- 2.8 continuity

def glossary_terms(glossary_md: str) -> list[str]:
    return [m.group(1).strip().lower() for m in re.finditer(r"^\s*[-*]\s*\*\*([^*]+)\*\*", glossary_md, re.M)]


def term_variants(chapters: dict[int, str], terms: list[str]) -> list[str]:
    """Glossary terms spelled differently across chapters (hyphen/space/joined/case)."""
    issues = []
    for t in terms:
        parts = re.split(r"[\s-]+", t)
        if len(parts) < 2:
            continue
        rx = re.compile(r"\b" + r"[\s-]?".join(map(re.escape, parts)) + r"\b", re.I)
        forms: dict[str, set[int]] = {}
        for n, text in chapters.items():
            for m in rx.finditer(prose(text)):
                form = m.group(0)
                key = form if form[0].islower() or form.isupper() else form.lower()
                forms.setdefault(key.replace("\n", " "), set()).add(n)
        if len({f.lower() for f in forms}) > 1:
            issues.append(f"'{t}' appears as " + ", ".join(f"'{f}' (ch {sorted(c)})" for f, c in forms.items()))
    return issues


# ---------------------------------------------------------------- 6.5 human edits

def edit_rate(before: str, after: str) -> dict:
    a, b = before.split(), after.split()
    if not a and not b:
        return {"words_before": 0, "changed": 0, "rate": 0.0}
    sm = SequenceMatcher(a=a, b=b, autojunk=False)
    same = sum(blk.size for blk in sm.get_matching_blocks())
    changed = max(len(a), len(b)) - same
    return {"words_before": len(a), "changed": changed, "rate": round(changed / max(len(a), 1), 3)}


def sd(xs: list[float]) -> float:
    return statistics.stdev(xs) if len(xs) > 1 else 0.0
