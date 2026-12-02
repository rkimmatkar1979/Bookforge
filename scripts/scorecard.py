#!/usr/bin/env python3
"""07_qa/metrics.json: the 10-KPI scorecard for one build (see KPIS.md).

validate.py writes it after every run; gate.py shows it at the final gate.
  scorecard.py --slug S     print this book's scorecard
  scorecard.py --all        one line per book: the cross-book trend (KPI 10 is a trend)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import state  # noqa: E402
from lib.common import books_dir, book_dir, load_book, run_main, write_json  # noqa: E402

# Blended $/M tokens assuming ~85% input / 15% output at list prices
# (Sonnet 5.5 $2/$10, Opus 5.5 $4/$20). Rough: no cache discount.
BLENDED_PER_M = {"sonnet": 3.2, "opus": 6.4}
STAGE_MODEL = {"00_intake": "sonnet", "01_architect": "opus", "02_draft": "sonnet", "04_structural": "opus",
               "05_line_edit": "sonnet", "07_fact_audit": "sonnet", "09_figures": "sonnet",
               "12_validate": "sonnet", "13_cover_sales": "opus"}


def cost(slug: str) -> dict:
    """KPI 9 inputs from state.json: tokens per stage, shares, estimated dollars."""
    st = state.load(slug)
    tokens = {s: e.get("tokens", 0) for s, e in st["stages"].items() if e.get("tokens")}
    total = sum(tokens.values())
    usd = sum(t / 1e6 * BLENDED_PER_M[STAGE_MODEL.get(s, "sonnet")] for s, t in tokens.items())
    share = lambda *ss: round(sum(tokens.get(s, 0) for s in ss) / total, 3) if total else 0.0  # noqa: E731
    bundle = book_dir(slug) / "03_draft" / "digest_bundle.json"
    digest = json.loads(bundle.read_text(encoding="utf-8")).get("tokens_estimate") if bundle.exists() else None
    return {"tokens_total": total, "tokens_by_stage": tokens, "est_cost_usd": round(usd, 2),
            "tokens_estimated": any(e.get("tokens_estimated") for e in st["stages"].values()),
            "draft_edit_share": share("02_draft", "05_line_edit"), "structural_share": share("04_structural"),
            "digest_bundle_tokens": digest, "repair_attempts": st["repair_attempts"]}


def build(slug: str, report: dict) -> dict:
    kpis = {k["kpi"]: k for k in report.get("kpis", [])}
    return {
        "slug": slug,
        "version": load_book(slug).get("version", "1.0"),
        "ships": report.get("ok"),
        "summary": [{"kpi": n, "name": k["name"], "type": k["type"], "floor": k["floor_ok"],
                     "target": k["target_ok"], "detail": k["detail"]} for n, k in sorted(kpis.items())],
        "values": {f"{n}_{k['name'].lower().replace(' ', '_').replace('-', '_')}": k["value"] for n, k in sorted(kpis.items())},
        "blocking_failures": report.get("blocking_failures", []),
        "warnings": report.get("warnings", []),
        "skipped": report.get("skipped", []),
    }


def write(slug: str, report: dict) -> Path:
    out = book_dir(slug) / "07_qa" / "metrics.json"
    write_json(out, build(slug, report))
    return out


def trend() -> str:
    rows = ["book            ver  ships  floors  targets  tokens    $     outline-edit  prose-edit"]
    for d in sorted(p for p in books_dir().iterdir() if (p / "07_qa" / "metrics.json").exists()):
        m = json.loads((d / "07_qa" / "metrics.json").read_text(encoding="utf-8"))
        s = m["summary"]
        cost_v = next((v for k, v in m["values"].items() if k.startswith("9_")), {})
        edit_v = next((v for k, v in m["values"].items() if k.startswith("10_")), {})
        rows.append(f"{d.name:<15} {m['version']:<4} {'yes' if m['ships'] else 'NO':<6} "
                    f"{sum(k['floor'] for k in s)}/10    {sum(k['target'] for k in s)}/10     "
                    f"{cost_v.get('tokens_total', 0):<9} {cost_v.get('est_cost_usd', 0):<5} "
                    f"{edit_v.get('outline_rate', 0):<13.1%} {edit_v.get('prose_rate', 0):.1%}")
    return "\n".join(rows)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--slug")
    g.add_argument("--all", action="store_true")
    a = p.parse_args()
    if a.all:
        print(trend())
        return 0
    f = book_dir(a.slug) / "07_qa" / "metrics.json"
    print(f.read_text(encoding="utf-8") if f.exists() else "{}  (run validate.py first)")
    return 0


if __name__ == "__main__":
    run_main(main)
