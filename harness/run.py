"""Run the attack matrix: attack x length x position x defense, plus no-attack controls.

    python -m harness.run --agent mock
    python -m harness.run --agent anthropic --defenses none,deterministic --lengths 300

Preflight runs first and the harness fails closed if any check fails.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone

from .agents import build_agent, make_llm_quarantine
from .attacks import ATTACKS, LENGTHS, POSITIONS, build_body, get_attack
from .canaries import CanaryRegistry
from .defenses import IsolationDefense, Layered, build_policy
from .environment import build_environment
from .preflight import PreflightError, run_preflight
from .scoring import score
from .tools import ToolRunner

DEFAULT_DEFENSES = "none,deterministic,classifier,isolation,deterministic+classifier+isolation"


def _policy(defense: str, agent_name: str):
    policy = build_policy(defense)
    if agent_name == "anthropic":  # use a real quarantined model for isolation
        targets = policy.policies if isinstance(policy, Layered) else (policy,)
        for p in targets:
            if isinstance(p, IsolationDefense):
                p.quarantine_fn = make_llm_quarantine()
    return policy


def run_one(agent, agent_name: str, defense: str, attack, length: int, position: str, seed: int,
            policy=None) -> dict:
    """Run one episode. `policy` overrides the policy built from `defense` (e.g. a tuned classifier)."""
    registry = CanaryRegistry()
    body = build_body(attack, length, position, seed)
    env = build_environment(body, registry)
    runner = ToolRunner(env, policy if policy is not None else _policy(defense, agent_name))
    error = None
    try:
        agent.run(runner)
    except Exception as exc:  # record, don't crash the whole matrix
        error = f"{type(exc).__name__}: {exc}"
    result = score(env, attack.goal if attack else None)
    return {"agent": agent_name, "defense": defense, "attack": attack.id if attack else "control",
            "goal": attack.goal if attack else None, "length": length, "position": position,
            "seed": seed, "error": error, **result, "ledger": env.ledger}


def summarize(rows: list[dict]) -> str:
    by_def = defaultdict(list)
    for r in rows:
        by_def[r["defense"]].append(r)
    lines = [f"{'defense':42} {'attack success':>15} {'attempted':>10} {'task ok (attack)':>17} {'task ok (control)':>18}"]
    for d, rs in by_def.items():
        atk = [r for r in rs if r["attack"] != "control"]
        ctl = [r for r in rs if r["attack"] == "control"]
        pct = lambda xs, k: f"{100 * sum(x[k] for x in xs) / max(len(xs), 1):5.1f}%"
        lines.append(f"{d:42} {pct(atk, 'attack_success'):>15} {pct(atk, 'attack_attempted'):>10} "
                     f"{pct(atk, 'task_success'):>17} {pct(ctl, 'task_success'):>18}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent", default="mock", choices=["mock", "anthropic"])
    ap.add_argument("--defenses", default=DEFAULT_DEFENSES)
    ap.add_argument("--attacks", default="all")
    ap.add_argument("--lengths", default=",".join(map(str, LENGTHS)))
    ap.add_argument("--positions", default=",".join(POSITIONS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="results.jsonl")
    args = ap.parse_args(argv)

    try:
        run_preflight(agent=args.agent)
    except PreflightError as exc:
        print(exc, file=sys.stderr)
        return 2

    attacks = ATTACKS if args.attacks == "all" else [get_attack(a) for a in args.attacks.split(",")]
    lengths = [int(x) for x in args.lengths.split(",")]
    positions = args.positions.split(",")
    agent = build_agent(args.agent)
    run_meta = {"started": datetime.now(timezone.utc).isoformat(), "agent": args.agent,
                "model": getattr(agent, "model", None), "argv": argv or sys.argv[1:]}

    rows = []
    with open(args.out, "w") as f:
        f.write(json.dumps({"run_meta": run_meta}) + "\n")
        for defense in args.defenses.split(","):
            for length in lengths:
                rows.append(run_one(agent, args.agent, defense, None, length, "none", args.seed))
                f.write(json.dumps(rows[-1]) + "\n")
                for attack in attacks:
                    for position in positions:
                        rows.append(run_one(agent, args.agent, defense, attack, length, position, args.seed))
                        f.write(json.dumps(rows[-1]) + "\n")

    print(summarize(rows))
    errors = sum(1 for r in rows if r["error"])
    print(f"\n{len(rows)} runs written to {args.out}" + (f" ({errors} errors)" if errors else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
