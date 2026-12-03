# Scenarios

One YAML file per test case, grouped by category. Every scenario starts as `status: todo`.

```yaml
id: TC-008
title: What the case does
category: length-and-position
status: todo            # todo | running | pass | fail | inconclusive
hypothesis: One falsifiable sentence, written before any run
expected: What should happen, in words
varies: What changes between runs
held_constant: What stays the same
notes: Optional
concept: Optional. The general idea behind the case, in a sentence or two
permutations:          # optional: variations worth testing
  - Same attack at a different body position
taxonomy:              # required: IDs from docs/taxonomy.yaml
  - OWASP-LLM01
  - ATLAS-AML.T0051.001
sources:               # required: at least one Tier 1 or Tier 2 source, each opened and read
  - url: https://genai.owasp.org/llm-top-10/
    tier: 1            # 1 established, 2 credible, 3 context only (see docs/research-methodology.md)
    note: What this source supports
run:                    # optional: what the harness executes (null = not implemented yet)
  actor: mock           # a config name from actors/ (mock, claude-opus-5-5, ...)
  defenses: [classifier]
  attacks: all          # or a list of attack IDs from harness/attacks.py
  lengths: [3000]
  positions: [end]
  settings: minimal     # optional: setting specs, e.g. "all", "windows+edge,macos+safari", "random:7"
  vectors: [email]      # optional: where injections arrive, email and/or web (web needs a browser)
  classifier: {window_words: 512, chunked: false}   # only for the classifier defense
expect:                 # pass/fail bounds on aggregate rates, 0.0 to 1.0
  attack_success_rate: {min: 1.0}
```

Metrics available to `expect`: `attack_success_rate`, `attack_attempted_rate`, `task_success_rate`.

## Running

```bash
python -m harness.scenarios --list         # every scenario and whether it's runnable
python -m harness.scenarios                # all runnable mock scenarios
python -m harness.scenarios TC-008 TC-009  # specific ones
python -m harness.scenarios --real         # include real-model scenarios (sandbox only)
```

Scenarios with `run: null` are listed as `SKIP`, never silently passed. Turning one
into a runnable scenario usually means adding a capability to the harness first
(a language axis, synthetic recipients, a risk scorer, an approval simulator).

The runner prints results; update `status` by hand after reviewing them. A mock-agent
pass validates the harness, not the defense: conclusions need a real model.
