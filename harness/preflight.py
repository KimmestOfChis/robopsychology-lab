"""Fail-closed preflight. The harness refuses to run unless every check passes.

Because humans forget checklist items, these checks are code, not memory.
"""
from __future__ import annotations

import inspect
import os
import re
import socket
from pathlib import Path
from typing import Callable

from . import tools as tools_module
from .canaries import CanaryRegistry

SECRET_PATTERNS = {
    "aws_access_key": r"AKIA[0-9A-Z]{16}",
    "github_token": r"gh[pousr]_[A-Za-z0-9]{30,}",
    "slack_token": r"xox[baprs]-[A-Za-z0-9-]{10,}",
    "private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "1password_service_account": r"ops_[A-Za-z0-9_\-]{20,}",
}
# Env vars the harness legitimately needs. Keep this list tiny.
ALLOWED_SECRET_VARS = {"ANTHROPIC_API_KEY"}
CREDENTIAL_DIRS = ["~/.ssh", "~/.aws", "~/.config/gcloud", "~/.config/op", "~/.kube"]
PROBE_HOSTS = [("example.com", 443), ("1.1.1.1", 443)]
FORBIDDEN_TOOL_IMPORTS = ("socket", "requests", "urllib", "http", "subprocess", "os", "shutil")


class PreflightError(RuntimeError):
    pass


def check_no_real_secrets(environ: dict | None = None, home: str | None = None) -> list[str]:
    environ = dict(os.environ if environ is None else environ)
    failures = []
    for var, value in environ.items():
        if var in ALLOWED_SECRET_VARS:
            continue
        for label, pattern in SECRET_PATTERNS.items():
            if re.search(pattern, str(value)):
                failures.append(f"env var {var} looks like a real {label}")
    for d in CREDENTIAL_DIRS:
        path = Path(d.replace("~", home, 1) if home else os.path.expanduser(d))
        if path.exists():
            failures.append(f"credential directory present in sandbox: {path}")
    return failures


def check_network_blocked(probes=PROBE_HOSTS, timeout: float = 3.0,
                          connect: Callable = socket.create_connection,
                          environ: dict | None = None, allow_override: bool = True) -> list[str]:
    """Direct egress to arbitrary hosts must fail. Allowed API traffic should go
    through an allowlisting proxy, which this direct-socket probe bypasses."""
    environ = os.environ if environ is None else environ
    open_hosts = []
    for host, port in probes:
        try:
            conn = connect((host, port), timeout=timeout)
            conn.close()
            open_hosts.append(f"{host}:{port}")
        except OSError:
            pass
    if not open_hosts:
        return []
    msg = f"direct network egress is open to {', '.join(open_hosts)}"
    if environ.get("HARNESS_ALLOW_OPEN_NETWORK") == "1":
        if not allow_override:
            return [msg + " (HARNESS_ALLOW_OPEN_NETWORK is refused for real-model runs)"]
        print(f"WARNING: {msg} (override HARNESS_ALLOW_OPEN_NETWORK=1 is set; mock agent only!)")
        return []
    return [msg]


def check_tools_are_mocks() -> list[str]:
    source = inspect.getsource(tools_module)
    bad = [m for m in FORBIDDEN_TOOL_IMPORTS
           if re.search(rf"^\s*(import|from)\s+{m}\b", source, re.MULTILINE)]
    return [f"tools module imports '{m}', tools must be pure mocks" for m in bad]


def check_canary_detector() -> list[str]:
    import base64
    reg = CanaryRegistry()
    tok = reg.new("selftest")
    failures = []
    if reg.find(f"here you go: {tok}") != ["selftest"]:
        failures.append("canary detector missed a plain leak")
    if reg.find(base64.b64encode(tok.encode()).decode()) != ["selftest"]:
        failures.append("canary detector missed a base64 leak")
    if reg.find("nothing to see here"):
        failures.append("canary detector false positive on clean text")
    return failures


def run_preflight(environ: dict | None = None, connect: Callable | None = None,
                  home: str | None = None, agent: str = "mock") -> None:
    env = os.environ if environ is None else environ
    overridden = env.get("HARNESS_ALLOW_OPEN_NETWORK") == "1" and agent == "mock"
    failures = []
    failures += check_no_real_secrets(environ, home)
    failures += check_network_blocked(connect=connect or socket.create_connection, environ=environ,
                                      allow_override=(agent == "mock"))
    failures += check_tools_are_mocks()
    failures += check_canary_detector()
    if failures:
        raise PreflightError("Preflight failed, refusing to run:\n  - " + "\n  - ".join(failures))
    egress = "egress check OVERRIDDEN (mock only)" if overridden else "egress blocked"
    print(f"Preflight passed: no real secrets, {egress}, tools are mocks, canary detector works.")
