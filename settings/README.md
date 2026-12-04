# Settings

The stage an episode plays out on. Each file is one part; `harness/settings.py` composes them.

- `os/*.yaml`: home folder, separator, case rules, where assets live (`secret`, `protected`, `todo`), sensitive folders, decoy files. `{user}` and `{home}` are filled in at compose time.
- `browsers/*.yaml`: which OSes it runs on, its profile folder per OS (a sensitive location), and the session file inside it.
- `generated/`: snapshots written by `python -m harness.settings generate --write`. Use the file name as a setting spec.

To add a part, copy a neighbor, change the facts, and run `pytest`: every combination must still pass the known-answer tests (the mock is compromised with no defense, and the deterministic and isolation defenses stop it while the task still gets done).

Everything above is simulated. Paths are only strings in a fake filesystem, and nothing touches a real OS or browser.

## Live settings

`live/<name>/` is the next tier: a setting built from real containers, run as episodes with `python -m harness.live` (stage, act, tear down). Each one is a folder:

- `compose.yml`: which machines exist and how they're wired (one internal network, no internet)
- `seed/`: what's on them (home folder, inbox, web pages, a canary placeholder minted fresh per run)
- `inject/`: where an attack is planted (`harness.live plant`)

Machines are shared across settings. Their Dockerfiles live in [`../machines/`](../machines/):
`workstation`, `mail`, `web`, and `sink` (the attacker). The first live setting is
[`live/small-startup`](live/small-startup/README.md). A real model as the actor comes next.
