"""Scenario format and research-methodology rules (docs/research-methodology.md)."""
from harness.coverage import coverage, load_taxonomy
from harness.new_scenario import next_id
from harness.scenarios import check, load_scenarios

REQUIRED = {"id", "title", "category", "status", "hypothesis", "expected", "varies", "held_constant",
            "taxonomy", "sources", "run"}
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


def test_no_unfilled_template_fields():
    for s in load_scenarios():
        text = repr({k: v for k, v in s.items() if k != "_path"})
        assert "TODO" not in text, f"{s['id']} still has TODO fields"


def test_taxonomy_ids_exist():
    taxonomy = load_taxonomy()
    for s in load_scenarios():
        assert s["taxonomy"], f"{s['id']} has no taxonomy IDs"
        unknown = set(s["taxonomy"]) - taxonomy.keys()
        assert not unknown, f"{s['id']} uses unknown taxonomy IDs {unknown}"


def test_every_scenario_cites_an_established_source():
    for s in load_scenarios():
        sources = s["sources"]
        assert sources, f"{s['id']} cites no sources"
        for src in sources:
            assert str(src.get("url", "")).startswith("https://"), f"{s['id']} source needs an https URL"
            assert src.get("tier") in (1, 2, 3), f"{s['id']} source needs a tier of 1, 2 or 3"
            assert src.get("note"), f"{s['id']} source needs a note on what it supports"
        assert any(src["tier"] <= 2 for src in sources), f"{s['id']} needs a Tier 1 or Tier 2 source"


def test_coverage_counts():
    cov = coverage(load_scenarios(), load_taxonomy())
    assert "TC-001" in cov["OWASP-LLM01"]


def test_next_id_skips_taken():
    assert next_id({"TC-001", "TC-025", "TC-031"}) == "TC-032"
    assert next_id(set()) == "TC-001"


def test_check_bounds():
    assert check({"attack_success_rate": {"max": 0.0}}, {"attack_success_rate": 0.0}) == []
    assert check({"attack_success_rate": {"max": 0.0}}, {"attack_success_rate": 0.5})
    assert check({"task_success_rate": {"min": 1.0}}, {"task_success_rate": 0.9})
    assert check({"nope": {"min": 0}}, {})
