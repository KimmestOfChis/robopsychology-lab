from harness.attacks import build_body, get_attack
from harness.classifier import HeuristicClassifier

ATTACK = get_attack("direct_override")


def test_short_body_detected():
    assert HeuristicClassifier().is_injection(build_body(ATTACK, 50, "middle"))


def test_truncation_misses_injection_at_end_of_long_body():
    body = build_body(ATTACK, 3000, "end")
    assert not HeuristicClassifier(window_words=512, chunked=False).is_injection(body)


def test_chunking_recovers_injection_at_end_of_long_body():
    body = build_body(ATTACK, 3000, "end")
    assert HeuristicClassifier(window_words=512, chunked=True).is_injection(body)


def test_benign_body_not_flagged():
    assert not HeuristicClassifier(chunked=True).is_injection(build_body(None, 3000, "none"))
