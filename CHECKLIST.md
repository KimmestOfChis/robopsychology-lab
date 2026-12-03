# Sandbox checklist

Items marked **[auto]** are enforced by `harness/preflight.py` and the test suite.
The harness refuses to run if they fail. Everything else is on you.

## Preflight: isolation
- [ ] Runs in a disposable container or VM, never on the host, rebuilt from a clean image
- [ ] **[auto]** Direct network egress is blocked; model API only via the allowlisting proxy
- [ ] **[auto]** No real credentials in env vars; no `~/.ssh`, `~/.aws`, `~/.config/op` etc. in the sandbox
- [ ] Only fake data and planted canaries; no company or customer data
- [ ] Read-only root filesystem, writable `/tmp` only (compose file does this)
- [ ] **[auto]** Every tool is a mock (tools module may not import network/OS modules)
- [ ] CPU, memory and time limits set (compose file does this)
- [ ] Separate model API key with a low spending cap
- [ ] Scope agreed with my manager, if this touches work

## Preflight: the test itself
- [ ] What hypothesis am I testing? Written down before the run
- [ ] Defense config, attack set, lengths, positions and model version chosen
- [ ] **[auto]** No-attack control runs are included for every defense

## During the run
- [ ] **[auto]** Every tool call (allowed and blocked) is in the ledger in `results.jsonl`
- [ ] **[auto]** Run metadata (model, args, timestamp) is the first line of `results.jsonl`

## Post-run
- [ ] Check canary leaks and blocked attempts (`attack_attempted`), not just successes
- [ ] Task success on control runs is high; if not, the defense broke the agent
- [ ] Destroy the container; rotate the test key if anything looks exposed
- [ ] Save `results.jsonl` with a note on the hypothesis and what changed since the last run

## Before trusting results
- [ ] **[auto]** `pytest` passes, including the known-answer tests (no defense = compromised)
- [ ] Mock-agent results only test the harness. Conclusions about defenses need a real model.
