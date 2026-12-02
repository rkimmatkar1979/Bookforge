"""Shared helpers for BookForge scripts. Stdlib + pyyaml + jsonschema only."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas"
TEMPLATES = ROOT / "templates"


class BookForgeError(Exception):
    """Raised for any expected, human-readable failure."""


def books_dir() -> Path:
    return Path(os.environ.get("BOOKFORGE_BOOKS_DIR", ROOT / "books"))


def book_dir(slug: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug or ""):
        raise BookForgeError(f"invalid slug '{slug}': use lowercase letters, digits and hyphens")
    return books_dir() / slug


def require_book(slug: str) -> Path:
    d = book_dir(slug)
    if not d.is_dir():
        raise BookForgeError(f"no job folder at {d}; run scripts/init_book.py --slug {slug}")
    return d


def base_parser(description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--slug", required=True, help="book job slug (folder under books/)")
    return p


def run_main(main) -> None:
    """Run main(); turn BookForgeError into a one-line stderr message and exit 1."""
    try:
        code = main()
    except BookForgeError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
    sys.exit(code or 0)


def find_tool(name: str) -> str:
    """Locate an external tool (typst, pandoc, java). Env BOOKFORGE_<NAME> overrides.

    Falls back to common Windows install locations so a fresh winget install works
    before the shell PATH is refreshed.
    """
    import glob
    import shutil

    env = os.environ.get(f"BOOKFORGE_{name.upper()}")
    if env:
        return env
    found = shutil.which(name)
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = {
        "typst": [os.path.join(local, "Microsoft", "WinGet", "Links", "typst.exe")],
        "pandoc": [os.path.join(local, "Pandoc", "pandoc.exe"), r"C:\Program Files\Pandoc\pandoc.exe"],
        "java": glob.glob(r"C:\Program Files\Eclipse Adoptium\*\bin\java.exe")
        + glob.glob(r"C:\Program Files\Java\*\bin\java.exe"),
    }.get(name, [])
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    raise BookForgeError(f"'{name}' not found on PATH; install it or set BOOKFORGE_{name.upper()}")


# ---------------------------------------------------------------- io

def load_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BookForgeError(f"missing file {path}")
    except json.JSONDecodeError as e:
        raise BookForgeError(f"{path} is not valid JSON: {e}")


def write_json(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_yaml(path: Path):
    import yaml

    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BookForgeError(f"missing file {path}")
    except yaml.YAMLError as e:
        raise BookForgeError(f"{path} is not valid YAML: {e}")


def schema_errors(instance, schema_name: str) -> list[str]:
    """Return readable error strings (empty list if valid)."""
    import jsonschema

    schema = load_json(SCHEMAS / schema_name)
    validator = jsonschema.Draft202012Validator(schema)
    out = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path)):
        where = "/".join(str(p) for p in err.absolute_path) or "(top level)"
        if err.validator == "required":
            missing = [r for r in err.validator_value if not isinstance(err.instance, dict) or r not in err.instance]
            for m in missing:
                out.append(f"missing required field '{m}'" + ("" if where == "(top level)" else f" in {where}"))
        elif err.validator == "additionalProperties":
            out.append(f"{where}: {err.message}")
        else:
            out.append(f"{where}: {err.message}")
    return out


def validate_or_fail(instance, schema_name: str, label: str) -> None:
    errs = schema_errors(instance, schema_name)
    if errs:
        raise BookForgeError(f"{label} invalid: " + "; ".join(errs))


def load_book(slug: str) -> dict:
    path = require_book(slug) / "01_spec" / "book.yaml"
    data = load_yaml(path)
    if not isinstance(data, dict):
        raise BookForgeError(f"{path} must be a YAML mapping")
    validate_or_fail(data, "book.schema.json", "book.yaml")
    if data["slug"] != slug:
        raise BookForgeError(f"book.yaml slug '{data['slug']}' does not match --slug '{slug}'")
    return data


def load_outline(slug: str) -> dict:
    path = require_book(slug) / "02_outline" / "outline.json"
    data = load_json(path)
    validate_or_fail(data, "outline.schema.json", "outline.json")
    return data


# ---------------------------------------------------------------- text

WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")
FOOTNOTE_DEF_RE = re.compile(r"^\[\^([^\]]+)\]:", re.M)
FOOTNOTE_REF_RE = re.compile(r"\[\^([^\]]+)\](?!:)")
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)")


def strip_markdown(text: str) -> str:
    """Prose only: drop raw blocks, images, link targets, markup characters."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"^\s*:::.*$", " ", text, flags=re.M)
    text = IMAGE_RE.sub(" ", text)
    text = LINK_RE.sub(r"\1", text)
    text = FOOTNOTE_REF_RE.sub("", text)
    text = re.sub(r"\{[#.][^}]*\}", " ", text)
    text = re.sub(r"^[#>\-*\s]+", "", text, flags=re.M)
    text = re.sub(r"[*_`]", "", text)
    return text


def word_count(text: str) -> int:
    return len(WORD_RE.findall(strip_markdown(text)))


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token for English JSON/prose)."""
    return (len(text) + 3) // 4


def chapter_files(folder: Path) -> dict[int, Path]:
    """Map chapter number -> NN-slug.md in folder."""
    out = {}
    if folder.is_dir():
        for p in sorted(folder.glob("[0-9][0-9]-*.md")):
            out[int(p.name[:2])] = p
    return out


def normalize_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()
