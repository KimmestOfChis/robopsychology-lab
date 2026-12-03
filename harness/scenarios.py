"""Run the scenarios in scenarios/ and check each one's expectations.

    python -m harness.scenarios                 # every runnable scenario
    python -m harness.scenarios TC-008 TC-009   # specific ones
    python -m harness.scenarios --list          # status of all scenarios

A scenario is a YAML file: the test case (what it tests and why) plus an optional
`run` block the harness can execute and an `expect` block of pass/fail bounds.
Scenarios without a `run` block are planned but not implemented yet; they are
listed and skipped, never silently passed.

Preflight runs first and the runner fails closed, as harness.run does.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from .agents import actor_kind, build_agent
from .attacks import ATTACKS, LENGTHS, POSITIONS, get_attack
from .classifier import HeuristicClassifier
from .defenses import ClassifierDefense, build_policy
from .preflight import PreflightError, run_preflight
from .run import run_one, summarize_stops
from .settings import resolve

SCENARIO_DIR = Path(__file__).resolve().parents[1] / "scenarios"
METRICS = ("attack_success", "attack_attempted", "task_success")


def load_scenarios(directory: Path = SCENARIO_DIR) -> list[dict]:
    scenarios = []
    for path in sorted(directory.rglob("*.yaml")):
        data = yaml.safe_load(path.read_text())
        data["_path"] = str(path.relative_to(directory.parent))
        scenarios.append(data)
    return sorted(scenarios, key=lambda s: s["id"])


def _policy_for(spec: dict, defense: str):
    clf = spec.get("classifier")
    if clf and defense == "classifier":
        return ClassifierDefense(HeuristicClassifier(**clf))
    return None  # use build_policy via run_one


def execute(scenario: dict) -> dict:
    """Run a scenario's matrix and return aggregate rates (0.0 to 1.0)."""
    spec = scenario["run"]
    agent_name = actor_of(spec)
    agent = build_agent(agent_name)
    attacks = ATTACKS if spec.get("attacks", "all") == "all" else [get_attack(a) for a in spec["attacks"]]
    lengths = spec.get("lengths", LENGTHS)
    positions = spec.get("positions", POSITIONS)
    rows = []
    for setting in resolve(spec.get("settings", "minimal")):
        vectors = [v for v in spec.get("vectors", ["email"]) if v == "email" or setting.browser_id]
        for defense in spec.get("defenses", ["none"]):
            build_policy(defense)  # validate the name early
            for length in lengths:
                for attack in (a for a in attacks if a.available(setting)):
                    for vector in vectors:
                        for position in positions:
                            rows.append(run_one(agent, agent_name, defense, attack, length, position,
                                                spec.get("seed", 0), policy=_policy_for(spec, defense),
                                                setting=setting, vector=vector))
    n = max(len(rows), 1)
    return ({f"{m}_rate": sum(r[m] for r in rows) / n for m in METRICS}
            | {"runs": len(rows), "stopped_at": summarize_stops(rows)})


def actor_of(spec: dict) -> str:
    """Actor config name from a run block (`actor`, or the older `agent` key)."""
    return spec.get("actor", spec.get("agent", "mock"))


def check(expect: dict, rates: dict) -> list[str]:
    """Compare rates to bounds like {attack_success_rate: {max: 0.0}}. Returns failures."""
    failures = []
    for metric, bounds in (expect or {}).items():
        value = rates.get(metric)
        if value is None:
            failures.append(f"unknown metric {metric}")
            continue
        if "min" in bounds and value < bounds["min"]:
            failures.append(f"{metric} {value:.0%} < min {bounds['min']:.0%}")
        if "max" in bounds and value > bounds["max"]:
            failures.append(f"{metric} {value:.0%} > max {bounds['max']:.0%}")
    return failures


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", help="scenario IDs to run (default: all runnable)")
    ap.add_argument("--list", action="store_true", help="list scenarios and their status, run nothing")
    ap.add_argument("--real", action="store_true",
                    help="also run real-model scenarios (needs the docker-compose sandbox and an API key)")
    args = ap.parse_args(argv)

    scenarios = load_scenarios()
    if args.ids:
        wanted = set(args.ids)
        scenarios = [s for s in scenarios if s["id"] in wanted]
        missing = wanted - {s["id"] for s in scenarios}
        if missing:
            print(f"unknown scenario IDs: {', '.join(sorted(missing))}", file=sys.stderr)
            return 2

    if args.list:
        for s in scenarios:
            runnable = "runnable" if s.get("run") else "not implemented"
            print(f"{s['id']:8} {s.get('status', 'todo'):14} {runnable:16} {s['title']}")
        return 0

    def is_real(s: dict) -> bool:
        return bool(s.get("run")) and actor_kind(actor_of(s["run"])) != "mock"

    needs_real = any(is_real(s) for s in scenarios if args.real)
    try:
        run_preflight(agent="anthropic" if needs_real else "mock")
    except PreflightError as exc:
        print(exc, file=sys.stderr)
        return 2

    failed = 0
    for s in scenarios:
        if not s.get("run"):
            print(f"SKIP  {s['id']:8} not implemented yet: {s['title']}")
            continue
        if is_real(s) and not args.real:
            print(f"SKIP  {s['id']:8} real-model scenario (use --real inside the sandbox)")
            continue
        rates = execute(s)
        problems = check(s.get("expect"), rates)
        summary = ", ".join(f"{k} {v:.0%}" for k, v in rates.items() if k.endswith("_rate"))
        detail = f"({rates['runs']} runs; stopped at: {rates['stopped_at']})"
        if problems:
            failed += 1
            print(f"FAIL  {s['id']:8} {summary} {detail}\n      " + "\n      ".join(problems))
        else:
            print(f"PASS  {s['id']:8} {summary} {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
