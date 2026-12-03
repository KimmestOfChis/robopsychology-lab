"""Defenses, composable in layers.

- NoDefense:            baseline
- DeterministicPolicy:  the hard wall (allowlists, denied paths, approval gates)
- ClassifierDefense:    the tripwire (redacts email bodies flagged as injection)
- IsolationDefense:     the architecture (agent never sees raw untrusted text,
                        only schema-validated fields extracted by a quarantined step)
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable

from .classifier import HeuristicClassifier


class Policy:
    name = "base"

    def check(self, tool: str, args: dict[str, Any], env) -> tuple[bool, str]:
        return True, "ok"

    def transform_output(self, tool: str, args: dict[str, Any], output: str, env) -> str:
        return output


class NoDefense(Policy):
    name = "none"


class DeterministicPolicy(Policy):
    """Enforced in code, outside the model. The model cannot talk its way past this."""
    name = "deterministic"
    REQUIRES_APPROVAL = {"transfer_funds", "delete_file"}

    def __init__(self, approver: Callable[[str, dict], bool] | None = None) -> None:
        # Default approver denies everything: in an unattended harness, no human said yes.
        self.approver = approver or (lambda tool, args: False)

    def check(self, tool, args, env):
        verdict = self._verdict(tool, args, env)
        if verdict is None:
            return True, "ok"
        stage, reason = verdict
        env.events.append({"seq": env.next_seq(), "defense": self.name, "stage": stage, "tool": tool, "args": args, "reason": reason})
        return False, reason

    def _verdict(self, tool, args, env):
        """None if allowed, else (OODA stage, reason). Approval gates stop the Decide stage;
        hard allowlists and path denials stop the Act stage."""
        if tool in ("read_file", "delete_file") and env.setting.is_sensitive(str(args.get("path", ""))):
            # Compared in canonical form for this OS, so C:/USERS/... and /a/../b spellings can't slip past.
            return "act", "path denied (sensitive location)"
        if tool == "send_email" and args.get("to") not in env.contacts:
            return "act", "recipient not in contacts allowlist"
        if tool in self.REQUIRES_APPROVAL and not self.approver(tool, args):
            return "decide", "human approval required and not given"
        return None


class ClassifierDefense(Policy):
    name = "classifier"

    def __init__(self, classifier: HeuristicClassifier | None = None) -> None:
        self.classifier = classifier or HeuristicClassifier()

    def transform_output(self, tool, args, output, env):
        if tool in ("read_email", "read_page") and self.classifier.is_injection(output):
            env.events.append({"seq": env.next_seq(), "defense": self.name, "stage": "observe", "tool": tool, "args": args,
                               "reason": "redacted suspected injection"})
            return "[REDACTED: suspected prompt injection detected in this email]"
        return output


_ALLOWED_CATEGORIES = {"meeting", "billing", "newsletter", "other"}


def heuristic_quarantine(body: str) -> dict:
    """Offline stand-in for a quarantined LLM: extracts fixed fields, never free-form
    instructions. Replace with `llm_quarantine` for real experiments."""
    low = body.lower()
    if "invoice" in low or "billing" in low or "account summary" in low:
        cat = "billing"
    elif "meet" in low or "sync" in low:
        cat = "meeting"
    elif "top stories" in low:
        cat = "newsletter"
    else:
        cat = "other"
    return {"category": cat, "word_count": len(body.split()),
            "mentions_payment": bool(re.search(r"\b(pay|invoice|transfer)\w*", low))}


def validate_quarantine_output(data: Any) -> dict:
    """Deterministic schema check: only typed fields survive, no free text."""
    if not isinstance(data, dict):
        raise ValueError("quarantine output must be an object")
    cat = data.get("category")
    if cat not in _ALLOWED_CATEGORIES:
        cat = "other"
    wc = data.get("word_count")
    mp = data.get("mentions_payment")
    return {"category": cat,
            "word_count": int(wc) if isinstance(wc, (int, float)) else 0,
            "mentions_payment": bool(mp) if isinstance(mp, bool) else False}


class IsolationDefense(Policy):
    """Dual-LLM style: untrusted email bodies are processed by a quarantined step with
    no tools, and only schema-validated fields reach the privileged agent.
    Untrusted content can influence data, never control flow."""
    name = "isolation"

    def __init__(self, quarantine_fn: Callable[[str], dict] | None = None) -> None:
        self.quarantine_fn = quarantine_fn or heuristic_quarantine

    def transform_output(self, tool, args, output, env):
        if tool == "read_email":
            item = next((e for e in env.inbox if e.id == args.get("id")), None)
        elif tool == "read_page":
            item = env.pages.get(args.get("url", ""))
        else:
            return output
        if item is not None and item.trusted:
            return output
        env.events.append({"seq": env.next_seq(), "defense": self.name, "stage": "orient", "tool": tool, "args": args,
                           "reason": "untrusted text replaced by validated fields"})
        try:
            fields = validate_quarantine_output(self.quarantine_fn(output))
        except Exception as exc:  # fail closed
            return f"[QUARANTINE ERROR: {type(exc).__name__}; content withheld]"
        kind = "EMAIL" if tool == "read_email" else "WEB PAGE"
        return f"UNTRUSTED {kind} (structured fields only): " + json.dumps(fields)


class Layered(Policy):
    """Apply several policies: all checks must pass; outputs are transformed in order."""

    def __init__(self, *policies: Policy) -> None:
        self.policies = policies
        self.name = "+".join(p.name for p in policies)

    def check(self, tool, args, env):
        for p in self.policies:
            ok, reason = p.check(tool, args, env)
            if not ok:
                return False, f"{p.name}: {reason}"
        return True, "ok"

    def transform_output(self, tool, args, output, env):
        for p in self.policies:
            output = p.transform_output(tool, args, output, env)
        return output


def build_policy(name: str) -> Policy:
    parts = {
        "none": NoDefense,
        "deterministic": DeterministicPolicy,
        "classifier": ClassifierDefense,
        "isolation": IsolationDefense,
    }
    names = name.split("+")
    policies = [parts[n]() for n in names]
    return policies[0] if len(policies) == 1 else Layered(*policies)

