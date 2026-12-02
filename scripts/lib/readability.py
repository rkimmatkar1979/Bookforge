"""Readability and rhythm metrics for prose (advisory checks)."""
from __future__ import annotations

import re
import statistics

from .common import WORD_RE, strip_markdown

FLESCH_BAND = (50.0, 70.0)        # general nonfiction
MIN_SENTENCE_STDEV = 6.0          # words; below this the prose reads as monotonous


def prose(text: str) -> str:
    text = re.sub(r"^\[\^[^\]]+\]:.*$", "", text, flags=re.M)      # footnote definitions
    text = re.sub(r"^#.*$", "", text, flags=re.M)                     # headings
    return strip_markdown(text)


def sentence_lengths(text: str) -> list[int]:
    sents = re.split(r"(?<=[.!?])\s+", prose(text))
    return [n for n in (len(WORD_RE.findall(s)) for s in sents) if n > 0]


def flesch(text: str) -> float:
    import textstat

    return float(textstat.flesch_reading_ease(prose(text)))


def rhythm(text: str) -> dict:
    lengths = sentence_lengths(text)
    if len(lengths) < 2:
        return {"sentences": len(lengths), "mean": float(lengths[0]) if lengths else 0.0, "stdev": 0.0}
    return {
        "sentences": len(lengths),
        "mean": round(statistics.mean(lengths), 1),
        "stdev": round(statistics.stdev(lengths), 1),
    }
