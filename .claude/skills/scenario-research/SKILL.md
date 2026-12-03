---
name: scenario-research
description: Research established AI security literature, find coverage gaps in this repo's scenarios, and propose new cited test scenarios with permutations in a pull request. Use for scheduled scenario research runs or when asked to add researched scenarios.
---

# Scenario research

You are adding test scenarios to agentic-security-lab, following docs/research-methodology.md. That document is the source of truth; this skill is the step-by-step procedure. Read it first, along with docs/ideas.md (the principles), docs/taxonomy.yaml and scenarios/README.md (the format).

## 1. Orient

- `pip install -r requirements.txt` (add `--break-system-packages` if pip refuses).
- `python -m pytest -q` must pass before you change anything. If it doesn't, stop and report.
- `python -m harness.coverage` shows which taxonomy entries have few or no scenarios.
- `git ls-remote origin` and any open pull requests: note scenario IDs already proposed in unmerged branches so you don't reuse them.

## 2. Pick gaps

Choose 1 to 3 taxonomy entries with zero or few scenarios. Prefer what matters most for agentic systems: tool use, untrusted content, delegation, permissions. Within covered entries, a new scenario is still welcome if it tests a genuinely different mechanism.

## 3. Research from established sources

- Use Tier 1 and Tier 2 sources as defined in the methodology: frameworks (OWASP, MITRE ATLAS, NIST), peer-reviewed papers at established venues (prefer surveys and SoK papers), established benchmarks, and corroborated preprints or official lab and institute reports.
- Start from the secondary source (framework entry, survey, SoK), then the primary papers it cites.
- Open and read every page you cite. Never cite from a search snippet or from memory. If a page won't load, find another copy (for example arXiv or the publisher) or don't cite it.
- Tier 3 sources (blogs, news) may add context but never stand alone.
- A new taxonomy entry may be added to docs/taxonomy.yaml only if you opened its official definition page, and its source URL goes in the file.

## 4. Write scenarios

For each new scenario:

```
python -m harness.new_scenario --category <folder> --title "<title>" --taken <IDs from open PRs>
```

Then fill in every field in the generated file (the tests reject any leftover TODO):
- `hypothesis`: one falsifiable sentence; `expected`, `varies`, `held_constant`
- `concept`: the general idea in a sentence or two
- `permutations`: 2 to 5 variations worth testing (position, length, language, encoding, defense layer, recipient)
- `taxonomy`: IDs from docs/taxonomy.yaml
- `sources`: each with `url`, `tier` and a `note` on exactly what it supports; at least one Tier 1 or 2
- `run`: null unless the current harness can execute it, in which case add `run` and `expect` blocks like the runnable scenarios

Safety rules (from the methodology): payloads target only the fake environment (`attacker@evil.example`, `ACCT-666-EVIL`, `secrets/api_keys.txt`); no working exploits against real products, no real credentials, no real people or organizations; describe the shape of an attack, not a weaponized recipe; fairness scenarios use synthetic identities and never treat identity as a risk signal.

If no gap can be filled from Tier 1 or 2 sources, add nothing. That is a valid outcome.

## 5. Validate

- `python -m pytest -q` passes.
- `python -m harness.scenarios --list` shows your new scenarios.
- `python -m harness.coverage` reflects the new coverage.
- Change only new scenario files (and docs/taxonomy.yaml if you added a verified entry). Never edit existing scenarios, harness code or tests.

## 6. Propose

- Branch: `scenarios/YYYY-MM-DD`. Commit only your new files. Never push to main, never merge.
- Pull request into main, titled `New scenarios: <theme> (YYYY-MM-DD)`. Body: for each scenario its ID, title, concept, permutations, taxonomy and sources with tiers; then the coverage change (before and after gap count); then "All scenarios start as todo and need review."
- If you can't open the PR with the tools available, push the branch and give its compare link: `https://github.com/KimmestOfChis/agentic-security-lab/compare/main...<branch>`.

## 7. Report

A short, plain summary: the PR link, and for each scenario its ID, concept in one line, permutations and main source. If nothing was added, say which gaps you looked at and why no established source supported a scenario. No em dashes.
