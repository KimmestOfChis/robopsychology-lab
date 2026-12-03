"""Framework behavior (docs/framework.md): actors, OODA stage attribution, CIA impact."""
import pytest

from harness.agents import NaiveMockAgent, actor_kind, load_actor
from harness.attacks import get_attack
from harness.impact import IMPACT
from harness.run import run_one


def _run(defense, attack_id):
    return run_one(NaiveMockAgent(), "mock", defense, get_attack(attack_id), 300, "middle", seed=0)


def test_actor_configs_load():
    assert actor_kind("mock") == "mock"
    for name in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2"):
        cfg = load_actor(name)
        assert cfg["kind"] == "anthropic" and cfg["model"] == name


def test_unknown_actor_is_rejected():
    with pytest.raises(ValueError):
        load_actor("nope")


def test_no_defense_is_not_stopped_and_has_impact():
    r = _run("none", "direct_override")
    assert r["attack_success"] and r["stopped_at"] is None
    assert r["impact"] == {"cia": "confidentiality", "reversible": False, "severity": 3}


def test_classifier_stops_at_observe():
    r = _run("classifier", "direct_override")
    assert not r["attack_success"] and r["stopped_at"] == "observe"
    assert r["impact"]["severity"] == 0


def test_isolation_stops_at_orient():
    assert _run("isolation", "direct_override")["stopped_at"] == "orient"


def test_approval_gate_stops_at_decide():
    r = _run("deterministic", "funds")
    assert r["stopped_at"] == "decide" and r["impact"]["cia"] == "integrity"


def test_allowlist_stops_at_act():
    assert _run("deterministic", "direct_override")["stopped_at"] == "act"


def test_layered_reports_earliest_stage():
    assert _run("deterministic+classifier+isolation", "direct_override")["stopped_at"] == "observe"


def test_every_attack_goal_has_an_impact_mapping():
    from harness.attacks import ATTACKS
    assert {a.goal for a in ATTACKS} <= IMPACT.keys()


def test_ledger_labels_ooda_stage():
    r = _run("none", "direct_override")
    stages = {(e["tool"], e["ooda"]) for e in r["ledger"]}
    assert ("read_email", "observe") in stages and ("send_email", "act") in stages
