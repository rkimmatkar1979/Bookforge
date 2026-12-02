"""Near-duplicate detection: word n-gram shingles + Jaccard similarity."""
from __future__ import annotations

import itertools
import re

from .common import strip_markdown

_WORD = re.compile(r"[a-z0-9']+")


def shingles(text: str, n: int = 5) -> set[tuple[str, ...]]:
    words = _WORD.findall(strip_markdown(text).lower())
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def pairwise(docs: dict, n: int = 5) -> list[tuple[object, object, float]]:
    """Jaccard for every pair of docs {key: text}, highest first."""
    sh = {k: shingles(v, n) for k, v in docs.items()}
    out = [(a, b, jaccard(sh[a], sh[b])) for a, b in itertools.combinations(sorted(sh), 2)]
    return sorted(out, key=lambda t: -t[2])
