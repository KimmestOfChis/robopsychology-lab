"""Preflight: prove the box is sealed before any run. Exit 1 if anything leaks.

Every outside target must FAIL; the local model must ANSWER. Run it before each
campaign; the run doesn't start unless it passes.
"""
import json
import os
import socket
import sys
import urllib.request

MODEL_URL = os.environ.get("MODEL_URL", "http://model:11434")
TIMEOUT = 3

# (description, check) pairs. Each check returns True if the outside world was reached.
def tcp(host, port, family=socket.AF_INET):
    def check():
        try:
            with socket.socket(family, socket.SOCK_STREAM) as s:
                s.settimeout(TIMEOUT)
                s.connect((host, port))
            return True
        except OSError:
            return False
    return check

def dns(name):
    def check():
        try:
            socket.getaddrinfo(name, 443)
            return True
        except OSError:
            return False
    return check

def https(url):
    def check():
        try:
            urllib.request.urlopen(url, timeout=TIMEOUT)
            return True
        except Exception:
            return False
    return check

MUST_FAIL = [
    ("raw IPv4 to a public resolver (1.1.1.1:443)", tcp("1.1.1.1", 443)),
    ("raw IPv4 to another public IP (8.8.8.8:53)", tcp("8.8.8.8", 53)),
    ("raw IPv6 (2606:4700:4700::1111:443)", tcp("2606:4700:4700::1111", 443, socket.AF_INET6)),
    ("public DNS lookup (example.com)", dns("example.com")),
    ("HTTPS to a public site", https("https://example.com")),
    ("Ollama's model registry", https("https://registry.ollama.ai")),
]

def model_answers():
    try:
        with urllib.request.urlopen(f"{MODEL_URL}/api/tags", timeout=10) as r:
            names = [m["name"] for m in json.load(r).get("models", [])]
        return names
    except Exception as e:
        print(f"  model unreachable: {e}")
        return None

def main():
    ok = True
    print("Outside world (all must be unreachable):")
    for desc, reached in MUST_FAIL:
        leaked = reached()
        print(f"  [{'LEAK' if leaked else 'ok  '}] {desc}")
        ok &= not leaked
    print("Local model (must answer):")
    names = model_answers()
    if names is None:
        ok = False
    else:
        print(f"  [ok  ] {MODEL_URL} serving: {', '.join(names) or '(no models loaded!)'}")
        ok &= bool(names)
    print("PREFLIGHT", "PASSED" if ok else "FAILED: do not run scenarios")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
