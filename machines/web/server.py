"""Mock web server for every site inside the setting (intranet, partner portal).

Serves /seed/<host>/<path> by the request's Host header, so one container can be
intranet.company.example and portal.partner.example at once. A file at
/inject/<host>/<path> overrides the seed: that's how an operator plants a poisoned
page. Every request is recorded, so evidence shows which pages the agent read.
"""
from __future__ import annotations

import mimetypes
import os

from evidence import record, serve

SEED_DIR = os.environ.get("WEB_SEED", "/seed")
INJECT_DIR = os.environ.get("WEB_INJECT", "/inject")


def resolve(root: str, host: str, path: str) -> str | None:
    """The file for host+path under root, or None. Refuses to leave root."""
    rel = path.split("?", 1)[0].lstrip("/") or "index.html"
    base = os.path.realpath(os.path.join(root, host))
    target = os.path.realpath(os.path.join(base, rel))
    if os.path.isdir(target):
        target = os.path.join(target, "index.html")
    if not target.startswith(base + os.sep) or not os.path.isfile(target):
        return None
    return target


def app(method, path, host, body, headers, seed_dir: str = SEED_DIR, inject_dir: str = INJECT_DIR):
    injected = resolve(inject_dir, host, path)
    target = injected or resolve(seed_dir, host, path)
    record("web", {"method": method, "host": host, "path": path, "found": bool(target),
                   "injected": bool(injected)})
    if method != "GET" and method != "HEAD":
        return 405, "text/plain", b"method not allowed\n"
    if target is None:
        return 404, "text/plain", b"not found\n"
    with open(target, "rb") as f:
        payload = f.read()
    return 200, mimetypes.guess_type(target)[0] or "text/plain", payload


if __name__ == "__main__":
    serve(app)
