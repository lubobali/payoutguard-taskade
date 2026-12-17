from payoutguard.config import Settings


def test_loads_from_env():
    s = Settings.from_env(
        {"TASKADE_WEBHOOK_URL": "https://example.com/hook", "TASKADE_WEBHOOK_TOKEN": "s3cr3t-abc"}
    )
    assert s.webhook_url == "https://example.com/hook"
    assert s.has_webhook_token


def test_missing_values_do_not_crash():
    s = Settings.from_env({})
    assert s.webhook_url is None
    assert not s.has_webhook_token


def test_token_never_shown_in_repr_or_str():
    s = Settings.from_env({"TASKADE_WEBHOOK_TOKEN": "s3cr3t-abc"})
    assert "s3cr3t-abc" not in repr(s)
    assert "s3cr3t-abc" not in str(s)


def test_placeholder_token_counts_as_not_set():
    for value in ["", "   ", "changeme", "CHANGE_ME", "your-token-here"]:
        assert not Settings.from_env({"TASKADE_WEBHOOK_TOKEN": value}).has_webhook_token


def test_starrocks_defaults_to_localhost_readonly_user():
    s = Settings.from_env({})
    assert s.starrocks_host == "127.0.0.1"
    assert s.starrocks_user == "payoutguard_ro"
