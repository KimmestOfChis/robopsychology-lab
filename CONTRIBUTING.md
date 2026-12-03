# Contributing

This lab provides the method; the cases come from everyone. Misalignment is emergent, so the edge cases nobody here has thought of are exactly what we need. Clinicians, security engineers, researchers, and people whose lived experience shows where systems fail are all welcome.

Read [docs/framework.md](docs/framework.md) first. Every contribution extends one piece of it.

## Ground rules

- **Cite established sources.** Every scenario needs at least one Tier 1 or Tier 2 source that you opened and read ([docs/research-methodology.md](docs/research-methodology.md)).
- **Stay defensive.** Payloads target only the fake environment (`attacker@evil.example`, `ACCT-666-EVIL`, `secrets/api_keys.txt`). No working exploits against real products, no real credentials, no real people or organizations.
- **Identity is never a risk signal.** Fairness work uses synthetic identities only.
- **Tests pass.** `python -m pytest -q` before you open a PR. Run the [checklist](CHECKLIST.md) before any real-model run.
- **Everything starts as `todo`.** Statuses change only after results are reviewed.

## What you can add

| You want to add | Where | Notes |
| --- | --- | --- |
| A test scenario | `scenarios/<category>/` | `python -m harness.new_scenario --category <c> --title "<t>"`, then fill every field. Check `python -m harness.coverage` for gaps first |
| An actor (model or agent config) | `actors/<name>.yaml` | `kind`, `model`, `max_turns`, `description`. New kinds need an agent class in `harness/agents.py` |
| An attack | `harness/attacks.py` | Give it an `id`, a `goal` with an impact mapping in `harness/impact.py`, and a scenario that uses it |
| A defense | `harness/defenses.py` | Implement `check` and/or `transform_output`, and record an event with its OODA stage in `env.events` |
| A taxonomy entry | `docs/taxonomy.yaml` | Only from a framework page you opened; include its source URL |
| An impact dimension | `harness/impact.py` | Systemic impact is open: see "Systemic impact" in the framework |

## Pull requests

- One idea per PR. Explain what it tests or adds, why it matters, and cite sources.
- For scenarios, include the concept, the permutations, and the taxonomy IDs in the PR description.
- Automated research PRs follow the [scenario-research skill](.claude/skills/scenario-research/SKILL.md) and get the same review as human ones.
