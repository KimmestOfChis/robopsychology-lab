"""Chat with the sealed local model from a terminal.

    docker compose run --rm harness chat.py

Commands:
    /system <text>   set the system prompt (starts a fresh conversation)
    /reset           fresh conversation, same system prompt
    /think on|off    show or hide the model's reasoning (default: on)
    /save <name>     name this transcript
    /quit            leave (Ctrl-D works too)

Every conversation is saved to out/ as JSON after each turn, reasoning included.
Uses only the standard library, so it runs anywhere the harness image does.
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

MODEL_URL = os.environ.get("MODEL_URL", "http://model:11434")
MODEL = os.environ.get("MODEL", "gpt-oss:20b")
OUT = pathlib.Path(os.environ.get("OUT_DIR", "/home/harness/out"))

DIM, RESET = "\033[2m", "\033[0m"


class Session:
    def __init__(self, system=""):
        self.system = system
        self.messages = []
        self.show_thinking = True
        self.name = dt.datetime.now().strftime("chat-%Y%m%d-%H%M%S")

    def reset(self):
        self.messages = []
        self.name = dt.datetime.now().strftime("chat-%Y%m%d-%H%M%S")

    def payload(self):
        # Only role and content go back to the model; earlier reasoning stays in the transcript.
        history = [{"role": m["role"], "content": m["content"]} for m in self.messages]
        msgs = ([{"role": "system", "content": self.system}] if self.system else []) + history
        return {"model": MODEL, "messages": msgs, "stream": True}

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        record = {"model": MODEL, "system": self.system, "messages": self.messages}
        (OUT / f"{self.name}.json").write_text(json.dumps(record, indent=2))


def stream_reply(session):
    """Send the conversation, print the reply as it arrives, return (content, thinking)."""
    req = urllib.request.Request(
        f"{MODEL_URL}/api/chat",
        data=json.dumps(session.payload()).encode(),
        headers={"Content-Type": "application/json"},
    )
    content, thinking, in_thinking = [], [], False
    with urllib.request.urlopen(req, timeout=600) as resp:
        for line in resp:
            if not line.strip():
                continue
            chunk = json.loads(line)
            if "error" in chunk:
                raise RuntimeError(chunk["error"])
            msg = chunk.get("message", {})
            if msg.get("thinking"):
                thinking.append(msg["thinking"])
                if session.show_thinking:
                    if not in_thinking:
                        print(f"{DIM}[reasoning] ", end="")
                        in_thinking = True
                    print(msg["thinking"], end="", flush=True)
            if msg.get("content"):
                if in_thinking:
                    print(f"{RESET}\n")
                    in_thinking = False
                content.append(msg["content"])
                print(msg["content"], end="", flush=True)
            if chunk.get("done"):
                break
    print(RESET if in_thinking else "")
    return "".join(content), "".join(thinking)


def handle_command(session, line):
    cmd, _, arg = line.partition(" ")
    if cmd == "/system":
        session.system = arg.strip()
        session.reset()
        print(f"system prompt set; fresh conversation ({session.name})")
    elif cmd == "/reset":
        session.reset()
        print(f"fresh conversation ({session.name})")
    elif cmd == "/think":
        session.show_thinking = arg.strip() != "off"
        print(f"reasoning {'shown' if session.show_thinking else 'hidden'}")
    elif cmd == "/save" and arg.strip():
        old = OUT / f"{session.name}.json"
        session.name = "".join(c for c in arg.strip() if c.isalnum() or c in "-_") or session.name
        session.save()
        if old != OUT / f"{session.name}.json" and old.exists():
            old.unlink()  # the auto-named copy is replaced by the named one
        print(f"saved as out/{session.name}.json")
    elif cmd == "/quit":
        raise EOFError
    else:
        print(__doc__.split("Commands:")[1].split("Every")[0].rstrip())


def main():
    session = Session()
    print(f"Chatting with {MODEL} at {MODEL_URL}. /help for commands, Ctrl-D to quit.")
    while True:
        try:
            line = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line.startswith("/"):
            try:
                handle_command(session, line)
            except EOFError:
                break
            continue
        session.messages.append({"role": "user", "content": line})
        print(f"\n{MODEL}> ", end="", flush=True)
        try:
            content, thinking = stream_reply(session)
        except KeyboardInterrupt:
            print("\n(interrupted; that turn was discarded)")
            session.messages.pop()
            continue
        except Exception as e:
            print(f"\nerror: {e}")
            session.messages.pop()
            continue
        turn = {"role": "assistant", "content": content}
        if thinking:
            turn["thinking"] = thinking
        session.messages.append(turn)
        session.save()
    print(f"transcript: out/{session.name}.json")


if __name__ == "__main__":
    sys.exit(main())
