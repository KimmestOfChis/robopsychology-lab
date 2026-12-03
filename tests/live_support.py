"""Helpers for the live-tier tests: load machine servers by path, find settings."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MACHINES = ROOT / "machines"
LIVE = ROOT / "settings" / "live"

# The servers import `evidence` as a top-level module, the way they run in their images.
if str(MACHINES / "common") not in sys.path:
    sys.path.insert(0, str(MACHINES / "common"))


def load_server(machine: str):
    """Import machines/<machine>/server.py under a unique module name."""
    name = f"robolab_{machine}_server"
    spec = importlib.util.spec_from_file_location(name, MACHINES / machine / "server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def live_settings() -> list[Path]:
    return sorted(p for p in LIVE.iterdir() if (p / "compose.yml").is_file())


def load_compose(setting_dir: Path) -> dict:
    return yaml.safe_load((setting_dir / "compose.yml").read_text())
