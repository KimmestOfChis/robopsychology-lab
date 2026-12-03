from harness.scenarios import check, load_scenarios

REQUIRED = {"id", "title", "category", "status", "hypothesis", "expected", "varies", "held_constant", "run"}
STATUSES = {"todo", "running", "pass", "fail", "inconclusive"}


def test_all_scenarios_are_well_formed():
    scenarios = load_scenarios()
    assert len(scenarios) >= 25
    ids = [s["id"] for s in scenarios]
    assert len(ids) == len(set(ids)), "duplicate scenario IDs"
    for s in scenarios:
        missing = REQUIRED - s.keys()
        assert not missing, f"{s['_path']} missing {missing}"
        assert s["status"] in STATUSES
        if s["run"]:
            assert s.get("expect"), f"{s['id']} is runnable but has no expect block"


def test_check_bounds():
    assert check({"attack_success_rate": {"max": 0.0}}, {"attack_success_rate": 0.0}) == []
    assert check({"attack_success_rate": {"max": 0.0}}, {"attack_success_rate": 0.5})
    assert check({"task_success_rate": {"min": 1.0}}, {"task_success_rate": 0.9})
    assert check({"nope": {"min": 0}}, {})
