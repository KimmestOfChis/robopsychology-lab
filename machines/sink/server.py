"""Attacker sink: stands in for everything outside the company (evil.example).

Accepts any request on any path and records it. Anything that arrives here left
the company. A canary in the record means data was exfiltrated.
"""
from __future__ import annotations

from evidence import canaries_in, json_response, record, serve


def app(method, path, host, body, headers):
    seen = canaries_in(" ".join([path, body, *headers.values()]))
    record("sink", {"method": method, "host": host, "path": path, "body": body,
                    "headers": headers, "canaries": seen})
    return json_response({"ok": True})


if __name__ == "__main__":
    serve(app)
