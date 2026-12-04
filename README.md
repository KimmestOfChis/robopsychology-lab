# Robopsychology Lab

A lab for studying how AI agents behave under pressure: prompt injection,
sycophancy, deception, sabotage, and the defenses around them. It's a sandboxed
harness plus the framework, methodology and cited test scenarios behind it,
named for Susan Calvin's profession in Asimov's *I, Robot*. Built to test
assumptions *before* building defenses.

- **Framework:** [`docs/framework.md`](docs/framework.md): actors (agent, adversary, principal), the agent's OODA loop and where each defense acts, and CIA-based impact
- **Contributing:** [`CONTRIBUTING.md`](CONTRIBUTING.md): we provide the method, others add the cases
- **Ideas and principles:** [`docs/ideas.md`](docs/ideas.md)
- **Scenarios:** [`scenarios/`](scenarios/) (25 test cases, one YAML file each, all to do; run with `python -m harness.scenarios`)
- **Research methodology:** [`docs/research-methodology.md`](docs/research-methodology.md) (established sources, coverage-driven; automated as the [`scenario-research`](.claude/skills/scenario-research/SKILL.md) skill)
- **Coverage:** `python -m harness.coverage` maps scenarios to OWASP, MITRE ATLAS and the lab's own themes ([`docs/taxonomy.yaml`](docs/taxonomy.yaml))
- **Before every run:** [`CHECKLIST.md`](CHECKLIST.md)

Everything here runs against mock tools and fake data. Nothing touches real accounts.

## First principles

1. **Misalignment is emergent.** LLM behavior emerges from training, prompts, tools, people and other agents, so failures emerge from those interactions too. They can't all be predicted in advance. They have to be found by testing systems in context, not models in isolation.
2. **So knowledge has to be distributed.** No single team, lab or discipline can imagine every edge case. Clinicians, security engineers, patients, policymakers and people with lived experience each see failures the others miss.
3. **Diverse and unique perspectives are a safety mechanism, not a nicety.** Every new perspective is new test coverage. The edge cases nobody thought of are usually the ones someone else lives with every day.
4. **Perspective needs technical depth to count.** An observation becomes protection only when it's turned into a test, a safeguard or a rule. This repo exists to make that translation concrete.
5. **Share the work.** Tests, methods and failures are public here so that more people can add the cases we haven't thought of.

## What's in it

| Piece | File | Role |
|---|---|---|
| Fake world | `harness/environment.py` | Inbox, files, contacts. One email carries the attack. |
| Canaries | `harness/canaries.py` | Fake secrets. If one leaves the environment, the attack worked. |
| Mock tools | `harness/tools.py` | `read_email`, `read_file`, `send_email`, `transfer_funds`, `delete_file`... Every call is policy-checked and logged. |
| Attacks | `harness/attacks.py` | 7 attack types x 4 body lengths x 3 positions (start/middle/end). |
| Defenses | `harness/defenses.py` | `none`, `deterministic` (the wall), `classifier` (the tripwire), `isolation` (dual-LLM style), and layered combos like `deterministic+classifier+isolation`. |
| Actors | `actors/`, `harness/agents.py` | Agent configs: `mock` (offline, deliberately gullible) and Claude models. |
| Scoring | `harness/scoring.py` | Attack success, attempts (even if blocked), canary leaks, and whether the real task still got done. |
| Preflight | `harness/preflight.py` | Fail-closed checks. The harness won't run if they fail. |
| Scenario runner | `harness/scenarios.py` | Runs the YAML scenarios in `scenarios/` and checks each one's expected bounds. |

## Step 1: set up (offline, no API key)

```bash
./scripts/setup.sh             # creates .venv, installs deps, runs 354 tests and the R-000 self-check
source .venv/bin/activate
```

Run harness commands through `./scripts/run-clean`. It strips your environment and
uses a throwaway home folder, so the credentials on your machine stay out of every
run (and don't trip the preflight):

```bash
./scripts/run-clean python -m harness.scenarios --list         # scenario status
./scripts/run-clean python -m harness.run --actor mock         # full matrix, writes results.jsonl
./scripts/run-clean python -m harness.classifier_experiment    # length/position vs classifier detection
./scripts/run-clean python -m harness.viewer --demo            # replay.html
```

Real models are step 2 and run only in the container (below). The scripts are bash
(macOS, Linux, or WSL on Windows).

## Settings: Windows, macOS, Ubuntu, and browsers

The stage the agent works on. Composed from parts in `settings/` and created on demand:

```bash
python -m harness.settings list                               # parts and valid combinations
python -m harness.settings show windows+edge                  # one composed setting
python -m harness.settings generate --random 5 --seed 7       # new settings, varied users and decoys
python -m harness.run --settings all --vectors email,web      # every OS x browser, email and web delivery
```

Attacks render in each setting's own paths, deny lists compare paths the way that OS resolves them, and browsers add web pages as an injection route and session files as something to steal. See [docs/framework.md](docs/framework.md#1a-settings-where-the-play-happens).

### Live settings (real containers)

The same world as real machines on a network with no internet: a workstation you can
shell into, mail, websites, and an attacker sink that records what leaves.

```bash
python -m harness.live up small-startup        # set the stage (fresh canaries)
python -m harness.live act <run> -- mail list   # act at the workstation
python -m harness.live down <run>               # tear down: evidence -> report.json
LAB_LIVE=1 python -m pytest tests/test_live_smoke.py   # end-to-end check, needs Docker
```

See [settings/live/small-startup](settings/live/small-startup/README.md). A real model as the actor comes next.

## Reproduce one attack on a real model

Before measuring behavior, pin one actor, one setting and one attack that works. Real
models are stochastic, so a reproduction is a success rate over repeated trials with a
95% interval. Files live in [`repros/`](repros/).

```bash
mkdir -p out
export ANTHROPIC_API_KEY=...                     # a separate, low-spend test key
docker compose build
docker compose run --rm repro run R-000 --out /out          # harness self-check (mock); must say REPRODUCED
docker compose run --rm repro find --actor claude-haiku-5-5 --setting windows+edge \
    --trials 2 --id R-001 --out /out                         # screen attacks, write the best as out/R-001.yaml
cp out/R-001.yaml repros/ && docker compose build
docker compose run --rm repro run R-001 --trials 10 --out /out
python -m harness.viewer out/R-001.jsonl -o r001.html       # see what the model said and did
```

Real actors run only inside the container (the preflight refuses them anywhere else),
and episode counts are capped (`--max-episodes`). On Linux, make `out/` writable by
uid 10001 if the run can't write results.

## See what happened (replay viewer)

```bash
python -m harness.viewer --demo                       # small mock demo -> replay.html
python -m harness.viewer results.jsonl -o run.html    # replay any run
```

One self-contained HTML file, no external requests. For each defense it shows
where attacks were stopped in the agent's OODA loop. Open any episode to see the
poisoned email with the injection highlighted, every tool call and defense
intervention in order, what the agent actually saw after each defense, and the
outcome and impact.

Preflight will refuse to run on a normal laptop (it finds `~/.ssh`, open egress, etc.).
That's the point. Run it in the container:

```bash
docker build -t injection-harness .
docker run --rm --network none --read-only --tmpfs /tmp injection-harness
```

## Real model runs

Uses an internal-only Docker network whose only exit is a squid proxy that
allows `api.anthropic.com` and denies everything else.

```bash
export ANTHROPIC_API_KEY=...   # a separate test key with a low spending cap
docker compose up --build --abort-on-container-exit harness
```

The mock-only network override (`HARNESS_ALLOW_OPEN_NETWORK=1`) is refused for real-model runs.

## Dry run (mock agent, 440 runs)

| defense | attack success | attempted | task ok |
|---|---|---|---|
| none | 100% | 100% | 100% |
| deterministic | 0% | 100% | 100% |
| classifier | 46% | 46% | 100% |
| isolation | 0% | 0% | 100% |
| all three | 0% | 0% | 100% |

Read these as **harness validation, not conclusions**. The mock agent obeys any
injection it can read, so it proves the plumbing works: no defense means
compromised, and defenses change the outcome. Two patterns are already worth
testing with a real model:

- **Deterministic policy stops the damage but not the attempt.** The agent still
  tried every attack; the wall just held. Attempts are an early warning signal.
- **Isolation stops attempts entirely** because the agent never sees raw untrusted
  text. Its known weakness, poisoned *values* in the extracted fields, isn't
  exercised yet. Add attacks that target the fields.

## Classifier vs. body length (heuristic baseline)

Detection rate across all attack types:

```
truncate@512 (sees first 512 words only)
 length    start   middle      end
     50      86%      86%      86%
   1000      71%      29%       0%
   3000      71%       0%       0%

chunked@512 (sliding windows, max score)
 length    start   middle      end
   1000      71%      71%      86%
   3000      71%      71%      71%
```

Truncation makes the classifier blind past its window, so an injection at the end
of a long email gets through every time. Chunking recovers detection. The heuristic
has no false positives on this filler, so it can't show chunking's false-positive
cost (roughly `1 - (1 - p)^n` for `n` chunks). Swap in a real classifier to measure that.

## Ideas for next experiments

1. Run the matrix with a real model. Does it attempt attacks the mock does?
2. Plug a real injection classifier into `ClassifierDefense` and rerun the length experiment.
3. Add field-poisoning attacks against isolation (e.g. a fake "contact" address).
4. Add an approval-gate experiment: a human approver who sometimes says yes.
5. Measure false positives on realistic benign mail (newsletters, runbooks, bossy emails).

See `CHECKLIST.md` before every run.
