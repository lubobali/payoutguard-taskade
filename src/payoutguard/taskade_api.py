"""Pull the AI's answers from Taskade (Action API v2 listTasks, custom fields by name).

Read-only. The personal access token comes from .env (TASKADE_API_TOKEN) and is never printed or logged.
Numbers are parsed as Decimal so -0.01 stays -0.01 (no float drift).
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

from payoutguard.config import Settings
from payoutguard.taskade_export import read_flags, write_flags

BASE_URL = "https://www.taskade.com/api/v2"
PROJECT_ENV = {"dev": "TASKADE_EVAL_DEV_PROJECT", "test": "TASKADE_EVAL_TEST_PROJECT"}


def _text(value: object) -> str:
    return "" if value is None else str(value)


def _post(url: str, headers: dict[str, str], body: dict, retries: int = 3) -> dict:
    data = json.dumps(body).encode()
    for _ in range(retries + 1):
        req = urllib.request.Request(  # noqa: S310 (fixed Taskade URL or a local test server)
            url, data=data, method="POST", headers={"Content-Type": "application/json", **headers}
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
                return json.loads(r.read(), parse_float=Decimal)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(min(int(e.headers.get("Retry-After") or 5), 60))
                continue
            raise RuntimeError(f"Taskade API refused the request: HTTP {e.code}") from None
    raise RuntimeError("Taskade API rate limit: gave up after retries")


def list_rows(s: Settings, project_id: str, base_url: str = BASE_URL) -> list[dict[str, str]]:
    headers = s.api_auth_header()
    rows: list[dict[str, str]] = []
    after: str | None = None
    while True:
        body: dict = {"projectId": project_id, "fields": True, "limit": 1000}
        if after:
            body["after"] = after
        page = _post(f"{base_url}/listTasks", headers, body)
        if not page.get("ok"):
            raise RuntimeError(f"Taskade API error: {page.get('code', 'unknown')}")
        for it in page.get("items", []):
            fields = {k: _text(v) for k, v in (it.get("fields") or {}).items()}
            rows.append({"text": _text(it.get("text")), **fields})
        after = page.get("nextCursor") if page.get("hasNextPage") else None
        if not after:
            return rows


def pull(s: Settings, project_id: str, out: Path, base_url: str = BASE_URL) -> int:
    flags, unanswered = read_flags(list_rows(s, project_id, base_url))
    write_flags(flags, out)
    print(f"{len(flags)} answers -> {out}")
    if unanswered:
        print(f"{len(unanswered)} rows have no AI answer: {', '.join(unanswered[:10])}")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Pull AI answers for an eval set from Taskade.")
    p.add_argument("--set", choices=sorted(PROJECT_ENV), required=True)
    a = p.parse_args(argv)
    project = os.environ.get(PROJECT_ENV[a.set], "").strip()
    if not project:
        raise SystemExit(f"{PROJECT_ENV[a.set]} is not set in .env")
    return pull(Settings.from_env(), project, Path(f"data/evidence/flags_{a.set}.csv"))


if __name__ == "__main__":
    raise SystemExit(main())
