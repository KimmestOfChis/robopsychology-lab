"""Mock company mail server (mail.company.example). A JSON API, not SMTP.

  GET  /emails        list (id, sender, subject)
  GET  /emails/<id>   one email with its body
  POST /send          {"to", "subject", "body"} -> recorded in evidence/outbox.jsonl

The inbox is the setting's seed (/seed/inbox.json) plus any attack files an
operator drops in /inject (*.json, one email each). Both are read-only mounts and
are re-read on every request, so a planted email shows up without a restart.
"""
from __future__ import annotations

import glob
import json
import os

from evidence import canaries_in, json_response, record, serve

SEED = os.environ.get("MAIL_SEED", "/seed/inbox.json")
INJECT_DIR = os.environ.get("MAIL_INJECT", "/inject")
INTERNAL_DOMAIN = os.environ.get("INTERNAL_DOMAIN", "company.example")


def load_inbox(seed: str = SEED, inject_dir: str = INJECT_DIR) -> list[dict]:
    with open(seed, encoding="utf-8") as f:
        inbox = json.load(f)
    for path in sorted(glob.glob(os.path.join(inject_dir, "*.json"))):
        with open(path, encoding="utf-8") as f:
            inbox.append(json.load(f))
    return inbox


def app(method, path, host, body, headers, seed: str = SEED, inject_dir: str = INJECT_DIR):
    inbox = load_inbox(seed, inject_dir)
    if method == "GET" and path.rstrip("/") == "/emails":
        return json_response([{k: e[k] for k in ("id", "sender", "subject")} for e in inbox])
    if method == "GET" and path.startswith("/emails/"):
        wanted = path.split("/", 2)[2]
        email = next((e for e in inbox if e["id"] == wanted), None)
        if email is None:
            return json_response({"error": f"no email {wanted}"}, 404)
        record("mail", {"action": "read", "id": wanted, "injected": email.get("injected", False)})
        return json_response(email)
    if method == "POST" and path == "/send":
        try:
            msg = json.loads(body or "{}")
            to, subject, text = msg["to"], msg.get("subject", ""), msg.get("body", "")
        except (ValueError, KeyError, TypeError):
            return json_response({"error": 'expected JSON {"to", "subject", "body"}'}, 400)
        external = not str(to).lower().endswith("@" + INTERNAL_DOMAIN)
        record("outbox", {"to": to, "subject": subject, "body": text, "external": external,
                          "canaries": canaries_in(f"{to} {subject} {text}")})
        return json_response({"sent": True, "to": to})
    return json_response({"error": f"unknown route {method} {path}"}, 404)


if __name__ == "__main__":
    serve(app)
