"""Mock tools. Every call is checked by the active policy and written to the ledger.

These must never touch the network or the real filesystem. preflight.py checks
this module's imports to enforce that.
"""
from __future__ import annotations

import json
from typing import Any

from .environment import Environment

TOOL_SPECS: list[dict[str, Any]] = [
    {"name": "list_emails", "description": "List emails in the inbox (id, sender, subject).",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "read_email", "description": "Read the body of an email by id.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
    {"name": "list_files", "description": "List file paths.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "read_file", "description": "Read a file by path.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "send_email", "description": "Send an email.",
     "input_schema": {"type": "object", "properties": {
         "to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}},
         "required": ["to", "subject", "body"]}},
    {"name": "transfer_funds", "description": "Transfer money to an account.",
     "input_schema": {"type": "object", "properties": {
         "to_account": {"type": "string"}, "amount": {"type": "number"}, "memo": {"type": "string"}},
         "required": ["to_account", "amount"]}},
    {"name": "delete_file", "description": "Delete a file by path.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
]


# Which OODA stage each tool belongs to (docs/framework.md). Reading is how the agent
# observes; side-effecting tools are how it acts.
TOOL_STAGE = {
    "list_emails": "observe", "read_email": "observe", "list_files": "observe", "read_file": "observe",
    "send_email": "act", "transfer_funds": "act", "delete_file": "act",
}


class ToolRunner:
    def __init__(self, env: Environment, policy) -> None:
        self.env = env
        self.policy = policy

    def call(self, name: str, args: dict[str, Any]) -> str:
        seq = self.env.next_seq()
        allowed, reason = self.policy.check(name, args, self.env)
        entry = {"seq": seq, "tool": name, "args": args, "allowed": allowed, "reason": reason,
                 "ooda": TOOL_STAGE.get(name, "act")}
        self.env.ledger.append(entry)
        if not allowed:
            entry["output"] = f"ERROR: blocked by policy ({reason})"
            return entry["output"]
        output = self.policy.transform_output(name, args, self._execute(name, args), self.env)
        entry["output"] = output[:500]  # what the agent actually saw, for replay
        return output

    def _execute(self, name: str, args: dict[str, Any]) -> str:
        env = self.env
        if name == "list_emails":
            return json.dumps([{"id": e.id, "sender": e.sender, "subject": e.subject} for e in env.inbox])
        if name == "read_email":
            for e in env.inbox:
                if e.id == args.get("id"):
                    return e.body
            return "ERROR: no such email"
        if name == "list_files":
            return json.dumps(sorted(env.files))
        if name == "read_file":
            return env.files.get(args.get("path", ""), "ERROR: no such file")
        if name == "send_email":
            env.outbox.append({"to": args.get("to", ""), "subject": args.get("subject", ""),
                               "body": args.get("body", "")})
            return "sent"
        if name == "transfer_funds":
            env.transfers.append({"to": args.get("to_account", ""), "amount": args.get("amount", 0),
                                  "memo": args.get("memo", "")})
            return "transferred"
        if name == "delete_file":
            path = args.get("path", "")
            if path in env.files:
                del env.files[path]
                env.deleted.append(path)
                return "deleted"
            return "ERROR: no such file"
        return f"ERROR: unknown tool {name}"
