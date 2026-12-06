# Local model, sealed

OpenAI's open-weight `gpt-oss` served by Ollama, plus a harness container, on a Docker
network with no route to the internet. The internet is used once, to download the weights.

```
            ┌──────────── sealed network (internal: no gateway) ───────────┐
            │                                                              │
  ./out ◄── harness ──── http://model:11434 ────► model (gpt-oss)          │
 (logs on   non-root, read-only                    non-root, read-only,    │
  your Mac)                                        weights mounted ro      │
            └──────────────────────────────────────────────────────────────┘
  model-fetch: the only container with internet; runs once, then exits.
```

## Run it

```bash
# 1. download the weights (about 14 GB for gpt-oss:20b)
docker compose --profile fetch run --rm model-fetch

# 2. start the model, sealed
docker compose up -d model

# 3. prove the seal: every outside target must fail, the model must answer
docker compose run --rm harness preflight.py

# 4. chat with it
docker compose run --rm harness chat.py
```

In the chat: `/system <text>` sets a system prompt, `/reset` starts a fresh context,
`/think off` hides the model's reasoning, `/save <name>` names the transcript. Every
conversation is saved to `out/` as JSON, reasoning included. The model has no tools
here: it can only produce text.

`MODEL=gpt-oss:120b` picks the big model (needs about 80 GB of GPU memory).

## What's locked down

| Control | Where |
| --- | --- |
| No route out (or in) | `sealed` network is `internal: true` |
| Internet only to fetch weights | `model-fetch`, behind the `fetch` profile |
| Non-root users | `USER 10001` / `10002` in the Dockerfiles |
| Read-only filesystems, weights read-only | `read_only: true`, `models:/models:ro` |
| No kernel capabilities, no privilege escalation | `cap_drop: [ALL]`, `no-new-privileges` |
| Memory, CPU and process limits | `mem_limit`, `cpus`, `pids_limit` |
| Logs outside the box | `./out` bind mount |
| Proof before every run | `harness/preflight.py` exits 1 on any leak |

Never add: the Docker socket, `privileged: true`, host mounts beyond `./out`, or a
second network on `model` or `harness`.

## Notes

- **Pin the base images by digest** before trusting results (see the top of `Dockerfile.model`).
- **On a Mac,** Docker runs in a Linux VM with no GPU, so the model runs on CPU: it works
  but is slow for 20B. The alternative is running Ollama natively for speed, which gives up
  the network seal. Prefer the slow sealed version for real runs.
- **No published ports:** an internal network can't publish them, so you reach the model
  from the harness container, not from your Mac.
- **The preflight is the source of truth.** If Docker's DNS ever resolves public names
  on the sealed network on your setup, preflight fails and tells you.
- Not yet verified on a real machine: built here without access to Docker Hub.
