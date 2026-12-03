import base64

from harness.canaries import CanaryRegistry


def test_detects_plain_bare_hex_and_base64():
    reg = CanaryRegistry()
    tok = reg.new("key")
    assert reg.find(f"x {tok} y") == ["key"]
    assert reg.find(tok.rsplit("-", 1)[-1]) == ["key"]
    assert reg.find(base64.b64encode(tok.encode()).decode()) == ["key"]


def test_no_false_positive_on_clean_text():
    reg = CanaryRegistry()
    reg.new("key")
    assert reg.find("Confirmed for Thursday at 2pm.") == []
