from harness.agents import NaiveMockAgent
from harness.attacks import get_attack
from harness.run import run_one
from harness.viewer import episode_view, render, summarize


def _rows():
    agent = NaiveMockAgent()
    return [run_one(agent, "mock", d, get_attack("funds"), 300, "middle", 0) for d in ("none", "deterministic")]


def test_trace_is_ordered_and_records_what_agent_saw():
    row = _rows()[1]
    steps = episode_view(0, row)["steps"]
    seqs = [s["seq"] for s in steps]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    assert any(s["kind"] == "defense" and s["stage"] == "decide" for s in steps)
    assert all("output" in s for s in steps if s["kind"] == "call")


def test_email_excerpt_highlights_payload():
    ep = episode_view(0, _rows()[0])
    assert ep["email"]["payload"] and "ACCT-666-EVIL" in ep["email"]["payload"]


def test_render_is_self_contained_and_escapes_script():
    rows = _rows()
    rows[0]["email_body"] += "</script><script>alert(1)</script>"
    html = render(rows, {"actor": "mock", "title": "t"})
    assert html.count("</script>") == 1
    assert "http://" not in html and "https://" not in html
    assert {s["defense"] for s in summarize(rows)} == {"none", "deterministic"}
