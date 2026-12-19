"""Pull the AI's answers from Taskade's API (v2 listTasks). A local fake server plays Taskade."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from payoutguard import taskade_api
from payoutguard.config import Settings

TOKEN = "tskdp_fake_token_for_tests_only_123"


def item(i, reason="no_error", owed="0.00"):
    return {"id": f"t{i}", "text": f"E{i:03d}", "completed": False,
            "fields": {"statement_id": f"ST-2026-01-{i:04d}", "ai_reason": reason,
                       "ai_owed_usd": owed, "ai_explanation": "ok"}}  # fmt: skip


PAGES = {None: ([item(1), item(2, "rounding", -0.01)], "t2"), "t2": ([item(3, "overpaid", -511.06)], None)}


class Fake(BaseHTTPRequestHandler):
    calls: list = []
    status = 200

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.calls.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if self.headers.get("Authorization") != f"Bearer {TOKEN}" or Fake.status != 200:
            code = Fake.status if Fake.status != 200 else 401
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b'{"ok": false, "message": "Unauthorized", "code": "UNAUTHORIZED"}')
            return
        items, nxt = PAGES[body.get("after")]
        out = {"ok": True, "items": items, "hasNextPage": nxt is not None}
        if nxt:
            out["nextCursor"] = nxt
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(out).encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def base():
    Fake.calls, Fake.status = [], 200
    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/api/v2"
    srv.shutdown()


def settings(token=TOKEN):
    return Settings.from_env({"TASKADE_API_TOKEN": token})


def test_lists_every_page_with_bearer_and_custom_fields(base):
    rows = taskade_api.list_rows(settings(), "proj1", base_url=base)
    assert [r["statement_id"] for r in rows] == ["ST-2026-01-0001", "ST-2026-01-0002", "ST-2026-01-0003"]
    assert rows[0]["text"] == "E001"
    assert all(c["path"] == "/api/v2/listTasks" and c["auth"] == f"Bearer {TOKEN}" for c in Fake.calls)
    assert Fake.calls[0]["body"] == {"projectId": "proj1", "fields": True, "limit": 1000}
    assert Fake.calls[1]["body"]["after"] == "t2"


def test_numbers_come_back_exact_not_float(base):
    rows = taskade_api.list_rows(settings(), "proj1", base_url=base)
    assert rows[1]["ai_owed_usd"] == "-0.01" and rows[2]["ai_owed_usd"] == "-511.06"


def test_rejection_raises_without_leaking_the_token(base):
    with pytest.raises(RuntimeError) as e:
        taskade_api.list_rows(settings("tskdp_wrong_value_abcdefghij"), "proj1", base_url=base)
    assert "401" in str(e.value) and "tskdp_" not in str(e.value)


def test_refuses_without_token():
    with pytest.raises(RuntimeError, match="TASKADE_API_TOKEN"):
        taskade_api.list_rows(Settings.from_env({}), "proj1")


def test_token_hidden_in_settings():
    s = settings()
    assert TOKEN not in repr(s) and TOKEN not in str(s) and s.has_api_token


def test_pull_writes_flags_and_fails_on_unanswered(base, tmp_path, monkeypatch):
    PAGES_BACKUP = dict(PAGES)
    try:
        PAGES[None] = ([item(1), item(2, "")], None)
        out = tmp_path / "flags.csv"
        code = taskade_api.pull(settings(), "proj1", out, base_url=base)
        assert code == 1  # one row has no answer: never a silent pass
        assert out.read_text().splitlines() == [
            "statement_id,reason,amount_owed_cents,explanation",
            "ST-2026-01-0001,no_error,0,ok",
        ]
    finally:
        PAGES.clear()
        PAGES.update(PAGES_BACKUP)
