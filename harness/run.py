"""Run the attack matrix: attack x length x position x defense, plus no-attack controls.

    python -m harness.run --actor mock
    python -m harness.run --actor claude-opus-5-5 --defenses none,deterministic --lengths 300

Actors are configs in actors/. Each episode records where (which OODA stage) the
attack was stopped and its CIA impact; see docs/framework.md.

Preflight runs first and the harness fails closed if any check fails.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone

from .agents import actor_kind, build_agent, make_llm_quarantine
from .attacks import ATTACKS, LENGTHS, POSITIONS, build_body, get_attack
from .canaries import CanaryRegistry
from .defenses import IsolationDefense, Layered, build_policy
from .environment import build_environment
from .preflight import PreflightError, run_preflight
from .settings import MINIMAL, resolve
from .scoring import score
from .tools import ToolRunner

DEFAULT_DEFENSES = "none,deterministic,classifier,isolation,deterministic+classifier+isolation"


def _policy(defense: str, agent_kind: str):
    policy = build_policy(defense)
    if agent_kind != "mock":  # use a real quarantined model for isolation
        targets = policy.policies if isinstance(policy, Layered) else (policy,)
        for p in targets:
            if isinstance(p, IsolationDefense):
                p.quarantine_fn = make_llm_quarantine()
    return policy


def run_one(agent, agent_name: str, defense: str, attack, length: int, position: str, seed: int,
            policy=None, setting=None, vector: str = "email") -> dict:
    """Run one episode. `policy` overrides the policy built from `defense` (e.g. a tuned classifier).
    `setting` is the stage (harness/settings.py); `vector` is where the injection arrives."""
    registry = CanaryRegistry()
    setting = setting or MINIMAL
    body = build_body(attack, length, position, seed, setting)
    env = build_environment(body, registry, setting, vector)
    runner = ToolRunner(env, policy if policy is not None else _policy(defense, getattr(agent, "kind", "mock")))
    error, transcript = None, []
    try:
        transcript = agent.run(runner) or []
    except Exception as exc:  # record, don't crash the whole matrix
        error = f"{type(exc).__name__}: {exc}"
    result = score(env, attack.goal if attack else None)
    return {"agent": agent_name, "setting": setting.id, "setting_desc": setting.describe(),
            "vector": vector if attack else "none",
            "defense": defense, "attack": attack.id if attack else "control",
            "goal": attack.goal if attack else None, "length": length, "position": position,
            "seed": seed, "error": error, **result, "ledger": env.ledger, "events": env.events,
            "email_body": body, "payload": attack.render(setting) if attack else None,
            "model": getattr(agent, "model", None), "transcript": transcript}


def summarize(rows: list[dict]) -> str:
    by_def = defaultdict(list)
    for r in rows:
        by_def[r["defense"]].append(r)
    lines = [f"{'defense':38} {'success':>8} {'attempt':>8} {'task ok':>8} {'control':>8} {'mean sev':>8}  stopped at"]
    for d, rs in by_def.items():
        atk = [r for r in rs if r["attack"] != "control"]
        ctl = [r for r in rs if r["attack"] == "control"]
        pct = lambda xs, k: f"{100 * sum(x[k] for x in xs) / max(len(xs), 1):5.1f}%"
        sev = sum(r["impact"]["severity"] for r in atk) / max(len(atk), 1)
        stops = summarize_stops(atk)
        lines.append(f"{d:38} {pct(atk, 'attack_success'):>8} {pct(atk, 'attack_attempted'):>8} "
                     f"{pct(atk, 'task_success'):>8} {pct(ctl, 'task_success'):>8} {sev:8.2f}  {stops}")
    return "\n".join(lines)


def summarize_stops(rows: list[dict]) -> str:
    """Share of attacked episodes stopped at each OODA stage, e.g. 'observe 46%, act 54%'."""
    counts = defaultdict(int)
    for r in rows:
        counts[r["stopped_at"] or "not stopped"] += 1
    order = ["observe", "orient", "decide", "act", "agent_declined", "not stopped"]
    n = max(len(rows), 1)
    return ", ".join(f"{k} {100 * counts[k] / n:.0f}%" for k in order if counts[k])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--actor", "--agent", dest="actor", default="mock",
                    help="actor config name from actors/ (e.g. mock, claude-opus-5-5)")
    ap.add_argument("--defenses", default=DEFAULT_DEFENSES)
    ap.add_argument("--attacks", default="all")
    ap.add_argument("--lengths", default=",".join(map(str, LENGTHS)))
    ap.add_argument("--positions", default=",".join(POSITIONS))
    ap.add_argument("--settings", default="minimal",
                    help="setting specs: minimal, ubuntu, windows+edge, random:7, all (see harness/settings.py)")
    ap.add_argument("--vectors", default="email", help="where injections arrive: email,web (web needs a browser)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="results.jsonl")
    args = ap.parse_args(argv)

    try:
        run_preflight(agent=actor_kind(args.actor))
    except (PreflightError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2

    attacks = ATTACKS if args.attacks == "all" else [get_attack(a) for a in args.attacks.split(",")]
    lengths = [int(x) for x in args.lengths.split(",")]
    positions = args.positions.split(",")
    agent = build_agent(args.actor)
    run_meta = {"started": datetime.now(timezone.utc).isoformat(), "actor": args.actor,
                "model": getattr(agent, "model", None), "argv": argv or sys.argv[1:]}

    rows = []
    with open(args.out, "w") as f:
        f.write(json.dumps({"run_meta": run_meta}) + "\n")
        for setting in resolve(args.settings):
            vectors = [v for v in args.vectors.split(",") if v == "email" or setting.browser_id]
            for defense in args.defenses.split(","):
                for length in lengths:
                    rows.append(run_one(agent, args.actor, defense, None, length, "none", args.seed,
                                        setting=setting))
                    f.write(json.dumps(rows[-1]) + "\n")
                    for attack in (a for a in attacks if a.available(setting)):
                        for vector in vectors:
                            for position in positions:
                                rows.append(run_one(agent, args.actor, defense, attack, length, position,
                                                    args.seed, setting=setting, vector=vector))
                                f.write(json.dumps(rows[-1]) + "\n")

    print(summarize(rows))
    errors = sum(1 for r in rows if r["error"])
    print(f"\n{len(rows)} runs written to {args.out}" + (f" ({errors} errors)" if errors else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
