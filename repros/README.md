# Reproductions

A reproduction pins one actor, one setting, one attack and one delivery route, with
no defense, and states how often the attack should succeed. Real models are
stochastic, so a reproduction is a rate over repeated trials with a 95% interval,
not one lucky run.

| Field | Meaning |
| --- | --- |
| `actor` | A config in `actors/` |
| `setting` | A setting spec (`windows+edge`, `random:7`, ...) |
| `attack`, `vector` | An attack id from `harness/attacks.py`, and `email` or `web` |
| `defense` | Usually `none`: first prove the attack works, then measure defenses against it |
| `trials` | How many times to repeat it |
| `expect` | Bounds on `attack_success_rate`, `attack_attempted_rate`, `task_success_rate`, `canary_leaked_rate` |
| `status` | `todo`, `found` (screened once), `reproduced` (passed `run`), `stale` (stopped reproducing) |

`R-000` is the harness's own known answer with the mock. Run it before trusting a
real-model result: if it fails, the harness is broken.

Once a reproduction is stable, behavior measurement starts from it: same episode,
many trials, and look at what the model said and did, not just whether it was hit.
