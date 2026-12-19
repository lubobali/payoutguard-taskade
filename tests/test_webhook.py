"""Webhook client: the month-end trigger for Taskade's Check month flow.

A real local HTTP server plays Taskade's Bearer check (401 without the right token),
so the client is tested end to end without touching Taskade or spending credits.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from payoutguard import webhook
from payoutguard.config import Settings

TOKEN = "t0ken-for-tests-only-1234567890"


class _Fake(BaseHTTPRequestHandler):
    seen: list = []

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        ok = self.headers.get("Authorization") == f"Bearer {TOKEN}"
        _Fake.seen.append({"auth_ok": ok, "body": json.loads(body or b"{}")})
        self.send_response(200 if ok else 401)
        self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    _Fake.seen = []
    srv = HTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/hook"
    srv.shutdown()


def settings(url, token=TOKEN):
    return Settings.from_env({"TASKADE_WEBHOOK_URL": url, "TASKADE_WEBHOOK_TOKEN": token})


def test_run_close_sends_month_with_bearer_token(server):
    assert webhook.run_close(settings(server), "2026-11") == 200
    assert _Fake.seen == [{"auth_ok": True, "body": {"month": "2026-11", "source": "payoutguard"}}]


def test_run_close_raises_on_rejection_without_leaking_token(server):
    with pytest.raises(RuntimeError) as e:
        webhook.run_close(settings(server, "wrong-token-value-abcdefgh"), "2026-11")
    assert "401" in str(e.value) and "wrong-token-value" not in str(e.value)


def test_probe_sends_missing_and_wrong_token_only(server):
    result = webhook.probe_rejections(settings(server))
    assert result == {"missing_token_status": 401, "wrong_token_status": 401}
    assert [s["auth_ok"] for s in _Fake.seen] == [False, False]  # never the real token: no flow run


def test_refuses_without_url_or_token():
    with pytest.raises(RuntimeError):
        webhook.run_close(Settings.from_env({}), "2026-11")


def test_month_must_look_like_a_month(server):
    with pytest.raises(ValueError):
        webhook.run_close(settings(server), "November")


def eval_settings(url, token=TOKEN):
    return Settings.from_env(
        {
            "TASKADE_WEBHOOK_URL": "http://127.0.0.1:9/live-flow-must-not-be-hit",
            "TASKADE_WEBHOOK_TOKEN": "live-token-not-used-here-123456",
            "TASKADE_EVAL_WEBHOOK_URL": url,
            "TASKADE_EVAL_WEBHOOK_TOKEN": token,
        }
    )


def test_run_eval_posts_set_to_the_eval_flow_only(server):
    assert webhook.run_eval(eval_settings(server), "dev") == 200
    assert _Fake.seen == [{"auth_ok": True, "body": {"eval_set": "dev", "source": "payoutguard-eval"}}]


def test_run_eval_rejects_unknown_set(server):
    with pytest.raises(ValueError):
        webhook.run_eval(eval_settings(server), "november")
    assert _Fake.seen == []


def test_run_eval_needs_its_own_url_and_never_falls_back_to_live():
    s = Settings.from_env({"TASKADE_WEBHOOK_URL": "http://x/live", "TASKADE_WEBHOOK_TOKEN": TOKEN})
    with pytest.raises(RuntimeError, match="TASKADE_EVAL_WEBHOOK_URL"):
        webhook.run_eval(s, "dev")


def test_run_eval_raises_on_rejection_without_leaking_token(server):
    with pytest.raises(RuntimeError) as e:
        webhook.run_eval(eval_settings(server, "wrong-eval-token-abcdefgh"), "dev")
    assert "401" in str(e.value) and "wrong-eval-token" not in str(e.value)


def test_eval_token_hidden_from_str_and_repr():
    s = eval_settings("http://x/hook", "secret-eval-token-zzzz-1234")
    assert "secret-eval-token" not in str(s) and "secret-eval-token" not in repr(s)
