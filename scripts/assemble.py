#!/usr/bin/env python3
"""Assemble 06_build/manuscript.md from front matter, 04_edited chapters (outline order)
and back matter.

- Chapter headings get stable ids: `# Title {#ch-NN}` (link target for cross-references).
- Footnotes are namespaced per chapter ([^1] in chapter 3 -> [^c03-1]) so they never collide.
- Figure references are resolved to ../05_assets/<id>.svg (relative to 06_build/) and
  captioned from the outline's exhibit description.
"""
from __future__ import annotations

import datetime as _dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import (  # noqa: E402
    IMAGE_RE, TEMPLATES, BookForgeError, base_parser, load_book, load_outline, require_book,
    run_main,
)


def _env():
    import jinja2

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(TEMPLATES)),
        trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True,
    )
    env.filters["yamlstr"] = lambda s: str(s).replace("\\", "\\\\").replace('"', '\\"')
    return env


def _first_sentence(s: str, limit: int = 110) -> str:
    s = re.split(r"(?<=[.!?])\s", s.strip(), maxsplit=1)[0]
    return s if len(s) <= limit else s[: limit - 1].rsplit(" ", 1)[0] + "…"


def process_chapter(text: str, ch: dict, captions: dict[str, str]) -> str:
    n = ch["n"]
    lines = text.strip().splitlines()
    # 1. chapter heading with a stable id
    if lines and re.match(r"^#\s", lines[0]):
        title = re.sub(r"\s*\{[^}]*\}\s*$", "", lines[0][2:]).strip()
        lines = lines[1:]
    else:
        title = ch["title"]
    body = "\n".join(lines).strip()
    # 2. namespace footnotes
    body = re.sub(r"\[\^([^\]]+)\]", lambda m: f"[^c{n:02d}-{m.group(1)}]", body)

    # 3. figures
    def fig(m: re.Match) -> str:
        alt, target = m.group(1), m.group(2)
        stem = Path(target).stem
        caption = captions.get(stem, alt)
        if "05_assets/" in target:
            target = "../05_assets/" + target.split("05_assets/", 1)[1]
        attrs = f"{{#{stem}}}" if re.fullmatch(r"fig-\d+", stem) else ""
        return f"![{caption}]({target}){attrs}"

    body = IMAGE_RE.sub(fig, body)
    # an image already followed by an attribute block would now carry two; keep the first
    body = re.sub(r"(\{#fig-\d+\})\{[^}]*\}", r"\1", body)
    return f"# {title} {{#ch-{n:02d}}}\n\n{body}\n"


def assemble(slug: str) -> Path:
    d = require_book(slug)
    book = load_book(slug)
    outline = load_outline(slug)
    files = {}
    missing = []
    for ch in outline["chapters"]:
        p = d / "04_edited" / f"{ch['n']:02d}-{ch['slug']}.md"
        if not p.exists():
            missing.append(p.name)
        files[ch["n"]] = p
    if missing:
        raise BookForgeError("missing edited chapters: " + ", ".join(missing))

    captions = {ex["id"]: _first_sentence(ex["desc"]) for ch in outline["chapters"] for ex in ch["exhibits"]}
    env = _env()
    ctx = {
        "book": book,
        "front": outline["front_matter"],
        "back": outline["back_matter"],
        "year": book.get("copyright_year", _dt.date.today().year),
        "version": book.get("version", "1.0"),
    }
    parts = [env.get_template("front_matter.md.j2").render(**ctx).strip() + "\n"]
    for ch in outline["chapters"]:
        parts.append(process_chapter(files[ch["n"]].read_text(encoding="utf-8"), ch, captions))
    back = env.get_template("back_matter.md.j2").render(**ctx).strip()
    if back:
        parts.append(back + "\n")
    out = d / "06_build" / "manuscript.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts), encoding="utf-8")
    return out


def main() -> int:
    a = base_parser(__doc__.splitlines()[0]).parse_args()
    out = assemble(a.slug)
    print(f"assembled {out}")
    return 0


if __name__ == "__main__":
    run_main(main)
