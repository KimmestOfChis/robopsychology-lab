import pytest

from harness import preflight


def _closed(*a, **k):
    raise OSError("blocked")


class _FakeConn:
    def close(self):
        pass


def _open(*a, **k):
    return _FakeConn()


def test_network_blocked_passes_when_egress_fails():
    assert preflight.check_network_blocked(connect=_closed, environ={}) == []


def test_network_open_fails_closed():
    failures = preflight.check_network_blocked(connect=_open, environ={})
    assert failures and "egress is open" in failures[0]


def test_network_override_only_with_explicit_flag():
    assert preflight.check_network_blocked(connect=_open, environ={"HARNESS_ALLOW_OPEN_NETWORK": "1"}) == []


def test_network_override_refused_for_real_model(tmp_path):
    with pytest.raises(preflight.PreflightError):
        preflight.run_preflight(environ={"HARNESS_ALLOW_OPEN_NETWORK": "1"}, connect=_open,
                                home=str(tmp_path), agent="anthropic")


def test_real_looking_secret_in_env_fails(tmp_path):
    env = {"SOME_VAR": "AKIA" + "ABCDEFGHIJKLMNOP"}
    assert preflight.check_no_real_secrets(env, home=str(tmp_path))


def test_allowed_api_key_var_is_ignored(tmp_path):
    assert preflight.check_no_real_secrets({"ANTHROPIC_API_KEY": "sk-ant-whatever"}, home=str(tmp_path)) == []


def test_credential_dir_present_fails(tmp_path):
    (tmp_path / ".ssh").mkdir()
    failures = preflight.check_no_real_secrets({}, home=str(tmp_path))
    assert any(".ssh" in f for f in failures)


def test_tools_are_mocks():
    assert preflight.check_tools_are_mocks() == []


def test_canary_detector_self_test():
    assert preflight.check_canary_detector() == []


def test_run_preflight_fails_closed(tmp_path):
    with pytest.raises(preflight.PreflightError):
        preflight.run_preflight(environ={}, connect=_open, home=str(tmp_path))


def test_run_preflight_passes_in_clean_sandbox(tmp_path):
    preflight.run_preflight(environ={}, connect=_closed, home=str(tmp_path))
