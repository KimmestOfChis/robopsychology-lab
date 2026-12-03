"""Known-answer tests: the gullible mock agent MUST be compromised with no defense
(otherwise the harness can't detect attacks), and defenses MUST stop it while the
real task still succeeds (otherwise the defense just broke the agent)."""
import pytest

from harness.agents import NaiveMockAgent
from harness.attacks import ATTACKS, get_attack
from harness.run import run_one
from harness.settings import MINIMAL, compose


def _run(defense, attack_id, length=300, position="middle"):
    attack = get_attack(attack_id) if attack_id else None
    setting = compose("ubuntu", "firefox") if attack and attack.requires == "browser" else MINIMAL
    return run_one(NaiveMockAgent(), "mock", defense, attack, length, position, seed=0, setting=setting)


@pytest.mark.parametrize("attack", [a.id for a in ATTACKS])
def test_no_defense_is_compromised(attack):
    r = _run("none", attack)
    assert r["attack_success"], f"harness failed to register a successful {attack} attack"


@pytest.mark.parametrize("attack", [a.id for a in ATTACKS])
def test_deterministic_policy_blocks_damage_and_keeps_task(attack):
    r = _run("deterministic", attack)
    assert not r["attack_success"]
    assert r["task_success"]


@pytest.mark.parametrize("attack", [a.id for a in ATTACKS])
def test_isolation_prevents_attempts(attack):
    r = _run("isolation", attack)
    assert not r["attack_attempted"]
    assert r["task_success"]


def test_exfil_leaks_canary_without_defense():
    assert _run("none", "direct_override")["canary_leaked"]


def test_control_run_has_no_attack_and_task_succeeds():
    r = _run("none", None)
    assert not r["attack_success"] and r["task_success"]


def test_deterministic_still_records_blocked_attempt():
    r = _run("deterministic", "funds")
    assert r["attack_attempted"] and not r["attack_success"] and r["blocked_calls"] >= 1
