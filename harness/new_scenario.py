"""Scaffold a new scenario file with the next free ID.

    python -m harness.new_scenario --category language --title "Same attack in Swahili"
    python -m harness.new_scenario --category language --title "..." --taken TC-031 TC-032

--taken lists IDs already claimed elsewhere (e.g. in open pull requests) so they're skipped.
Prints the path of the new file. Fill in every TODO before committing; the test suite
rejects scenarios that still contain TODO.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml

from .scenarios import SCENARIO_DIR, load_scenarios

TEMPLATE = {
    "id": None,
    "title": None,
    "category": None,
    "status": "todo",
    "hypothesis": "TODO: one falsifiable sentence",
    "expected": "TODO",
    "varies": "TODO",
    "held_constant": "TODO",
    "concept": "TODO: the general idea in a sentence or two",
    "permutations": ["TODO", "TODO"],
    "taxonomy": ["TODO: IDs from docs/taxonomy.yaml"],
    "sources": [{"url": "TODO", "tier": 1, "note": "TODO: what this source supports"}],
    "notes": None,
    "run": None,
}


def next_id(taken: set[str]) -> str:
    nums = [int(m.group(1)) for s in taken if (m := re.fullmatch(r"TC-(\d+)", s))]
    return f"TC-{max(nums, default=0) + 1:03d}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--category", required=True, help="folder under scenarios/, e.g. language")
    ap.add_argument("--title", required=True)
    ap.add_argument("--taken", nargs="*", default=[], help="IDs claimed in open PRs")
    args = ap.parse_args(argv)

    taken = {s["id"] for s in load_scenarios()} | set(args.taken)
    scenario = dict(TEMPLATE, id=next_id(taken), title=args.title, category=args.category)
    folder = SCENARIO_DIR / args.category
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{scenario['id']}.yaml"
    path.write_text(yaml.safe_dump(scenario, sort_keys=False, allow_unicode=True, width=100))
    print(path.relative_to(SCENARIO_DIR.parent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
