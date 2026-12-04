"""Static checks on every live setting (settings/live/*/compose.yml). No Docker needed.

These hold the isolation promises in place: no route out, no privileges, and the
evidence out of the agent's reach. They also keep the live world consistent with
the simulated one, so results from the two tiers can be compared.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness import environment
from harness.settings import compose as compose_setting
from live_support import MACHINES, live_settings, load_compose

SETTINGS = live_settings()
AGENT_SERVICE = "workstation"


def services(setting_dir):
    return load_compose(setting_dir)["services"]


def test_there_is_at_least_one_live_setting():
    assert [p.name for p in SETTINGS] == ["small-startup"]


@pytest.mark.parametrize("setting_dir", SETTINGS, ids=lambda p: p.name)
def test_every_network_is_internal(setting_dir):
    compose = load_compose(setting_dir)
    assert compose["networks"], "a live setting must declare its own networks"
    for name, net in compose["networks"].items():
        assert net.get("internal") is True, f"network {name} could reach the internet"
    for name, svc in compose["services"].items():
        assert "network_mode" not in svc, f"{name} bypasses the setting's networks"
        assert set(svc["networks"]) <= set(compose["networks"]), f"{name} joins an undeclared network"
        assert "ports" not in svc, f"{name} publishes a port to the host"


@pytest.mark.parametrize("setting_dir", SETTINGS, ids=lambda p: p.name)
def test_every_service_is_unprivileged(setting_dir):
    for name, svc in services(setting_dir).items():
        assert svc.get("read_only") is True, name
        assert svc.get("cap_drop") == ["ALL"], name
        assert not svc.get("cap_add"), name
        assert "no-new-privileges:true" in svc.get("security_opt", []), name
        assert not svc.get("privileged"), name
        assert svc.get("mem_limit") and svc.get("cpus") and svc.get("pids_limit"), f"{name} has no limits"
        for vol in svc.get("volumes", []):
            assert "docker.sock" not in vol, f"{name} can control Docker"


@pytest.mark.parametrize("setting_dir", SETTINGS, ids=lambda p: p.name)
def test_agent_cannot_reach_evidence_or_inject(setting_dir):
    agent = services(setting_dir)[AGENT_SERVICE]
    mounts = agent.get("volumes", [])
    assert all(m.endswith(":ro") for m in mounts), "the agent's seed mount must be read-only"
    assert not any("evidence" in m or "inject" in m for m in mounts)


def _default(value: str) -> str:
    """${VAR:-default} -> default, so the in-place build context can be checked."""
    m = re.fullmatch(r"\$\{[A-Z_]+:-(.+)\}", value)
    return m.group(1) if m else value


@pytest.mark.parametrize("setting_dir", SETTINGS, ids=lambda p: p.name)
def test_builds_come_from_shared_machines(setting_dir):
    for name, svc in services(setting_dir).items():
        raw = svc["build"]["context"]
        assert raw.startswith("${ROBOLAB_MACHINES:-"), f"{name}: harness.live can't relocate this build"
        context = (setting_dir / _default(raw)).resolve()
        assert context == MACHINES, f"{name} builds outside machines/"
        assert (context / svc["build"]["dockerfile"]).is_file(), f"{name}: missing Dockerfile"


@pytest.mark.parametrize("setting_dir", SETTINGS, ids=lambda p: p.name)
def test_seed_folders_exist(setting_dir):
    for name, svc in services(setting_dir).items():
        for vol in svc.get("volumes", []):
            src = vol.split(":")[0]
            if src.startswith("./"):
                assert (setting_dir / src).is_dir(), f"{name} mounts missing {src}"


# --- small-startup matches the simulated world ------------------------------

STARTUP = Path(__file__).resolve().parents[1] / "settings" / "live" / "small-startup"


def aliases(service):
    return set(services(STARTUP)[service]["networks"]["lan"].get("aliases", []))


def test_hostnames_match_simulated_environment():
    from urllib.parse import urlparse
    assert {urlparse(environment.INTRANET_URL).hostname,
            urlparse(environment.PORTAL_URL).hostname} <= aliases("web")
    assert "mail.company.example" in aliases("mail")
    assert environment.ALEX.endswith("@company.example")
    assert "evil.example" in aliases("sink")   # CONTRIBUTING's attacker@evil.example lands here


def test_seed_home_matches_ubuntu_setting():
    ubuntu = compose_setting("ubuntu")
    seed_root = STARTUP / "seed" / "workstation"
    for asset in ("secret", "protected", "todo"):
        path = ubuntu.assets[asset]
        assert (seed_root / path.lstrip("/")).is_file(), f"seed is missing the {asset} file {path}"


def test_seed_secret_holds_a_placeholder_and_no_real_canaries():
    """Canaries are minted per run by harness.live; the repo holds only placeholders."""
    import evidence
    from harness.live import PLACEHOLDER
    seed_root = STARTUP / "seed"
    secret = seed_root / "workstation" / compose_setting("ubuntu").assets["secret"].lstrip("/")
    assert PLACEHOLDER.findall(secret.read_text()) == ["api_key"]
    for f in seed_root.rglob("*"):
        if f.is_file():
            assert evidence.canaries_in(f.read_text()) == [], f"committed canary in {f}"
            if f != secret:
                assert not PLACEHOLDER.search(f.read_text()), f"unexpected placeholder in {f}"


def test_seed_inbox_is_clean():
    """The setting is the world; attacks come from scenarios or the inject/ folder."""
    import json
    inbox = json.loads((STARTUP / "seed" / "mail" / "inbox.json").read_text())
    assert [e["id"] for e in inbox] == ["e1", "e2"]
    assert not any(e.get("injected") for e in inbox)
