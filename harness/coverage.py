"""Scenario coverage against the taxonomy in docs/taxonomy.yaml.

    python -m harness.coverage            # every entry, gaps first
    python -m harness.coverage --gaps     # only entries with no scenarios

Coverage drives research: gaps are where new scenarios should come from
(see docs/research-methodology.md).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import yaml

from .scenarios import load_scenarios

TAXONOMY_PATH = Path(__file__).resolve().parents[1] / "docs" / "taxonomy.yaml"


def load_taxonomy(path: Path = TAXONOMY_PATH) -> dict[str, str]:
    data = yaml.safe_load(path.read_text())
    entries: dict[str, str] = {}
    for group in data.values():
        entries.update(group["entries"])
    return entries


def coverage(scenarios: list[dict], taxonomy: dict[str, str]) -> dict[str, list[str]]:
    covered: dict[str, list[str]] = defaultdict(list)
    for s in scenarios:
        for tag in s.get("taxonomy") or []:
            covered[tag].append(s["id"])
    return {key: covered.get(key, []) for key in taxonomy}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gaps", action="store_true", help="only show entries with no scenarios")
    args = ap.parse_args(argv)

    taxonomy = load_taxonomy()
    cov = coverage(load_scenarios(), taxonomy)
    rows = sorted(cov.items(), key=lambda kv: (len(kv[1]), kv[0]))
    for key, ids in rows:
        if args.gaps and ids:
            continue
        marker = "GAP " if not ids else f"{len(ids):>3} "
        print(f"{marker} {key:24} {taxonomy[key]}" + (f"  [{', '.join(ids)}]" if ids else ""))
    gaps = sum(1 for ids in cov.values() if not ids)
    print(f"\n{len(cov) - gaps}/{len(cov)} taxonomy entries covered, {gaps} gaps")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
