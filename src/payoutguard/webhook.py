"""Month-end trigger: POST to Taskade's "Check month" webhook with a Bearer token.

The token comes from .env (TASKADE_WEBHOOK_TOKEN) and is never printed or logged.
`probe` sends only a missing and a wrong token, so it never starts the flow (no AI credits).
"""

from __future__ import annotations

import argparse
import json
import re
import secrets
import urllib.error
import urllib.request
from pathlib import Path

from payoutguard.config import Settings

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
EVIDENCE = Path("data/evidence/webhook_test.json")


def _post(url: str, headers: dict[str, str], payload: dict) -> int:
    req = urllib.request.Request(  # noqa: S310 (URL comes from our own .env)
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def _need_url(s: Settings) -> str:
    if not s.webhook_url:
        raise RuntimeError("TASKADE_WEBHOOK_URL is not set")
    return s.webhook_url


def run_close(s: Settings, month: str) -> int:
    if not _MONTH.match(month):
        raise ValueError(f"month must be YYYY-MM, got {month!r}")
    status = _post(_need_url(s), s.webhook_auth_header(), {"month": month, "source": "payoutguard"})
    if not 200 <= status < 300:
        raise RuntimeError(f"Taskade rejected the month-end trigger: HTTP {status}")
    return status


def probe_rejections(s: Settings) -> dict[str, int]:
    url = _need_url(s)
    payload = {"month": "probe", "source": "payoutguard-probe"}
    wrong = {"Authorization": f"Bearer {secrets.token_urlsafe(24)}"}
    return {"missing_token_status": _post(url, {}, payload), "wrong_token_status": _post(url, wrong, payload)}


def _save(update: dict) -> None:
    data = json.loads(EVIDENCE.read_text()) if EVIDENCE.exists() else {}
    data.update(update)
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Trigger or probe the Taskade month-end webhook.")
    sub = p.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="start Check month for a month (spends AI credits)")
    run.add_argument("--month", required=True)
    sub.add_parser("probe", help="send missing + wrong token only (never starts the flow)")
    a = p.parse_args(argv)
    s = Settings.from_env()
    if a.cmd == "run":
        status = run_close(s, a.month)
        _save({"right_token_status": status})
        print(f"accepted: HTTP {status}")
    else:
        result = probe_rejections(s)
        _save(result)
        print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
