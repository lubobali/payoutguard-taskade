"""The 6 acceptance tests from PLAN.md: the definition of done.

Each test checks a real artifact. Until the step that makes it exists, the test is skipped
with the step number, so `pytest -rs` lists exactly what is left to build.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
from pathlib import Path

import pytest

from payoutguard.contract import _FICTIONAL_EMAIL
from payoutguard.evals import load_answers, load_key, release_problems

pytestmark = pytest.mark.acceptance

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
STATEMENTS = DATA / "statements.csv"  # Step 2: export from StarRocks
STARROCKS_TOTALS = DATA / "starrocks_totals.json"  # Step 2
TEST_KEY = DATA / "eval" / "test_key.csv"  # Step 3: held-out key, frozen (MANIFEST.json)
DASHBOARD_TOTALS = DATA / "evidence" / "dashboard_totals.json"  # Step 4: read from the Taskade dashboard
ACCESS_TEST = DATA / "evidence" / "access_test.json"  # Step 5: 2 agents + 1 unmatched login
APPROVAL_TEST = DATA / "evidence" / "approval_test.json"  # Step 5: outbound actions need approval
WEBHOOK_TEST = DATA / "evidence" / "webhook_test.json"  # Step 6: wrong/missing token rejected
FLAGS_TEST = DATA / "evidence" / "flags_test.csv"  # Step 7: AI answers pulled from Taskade (make pull-eval)


def need(path: Path, step: int) -> Path:
    if not path.exists():
        pytest.skip(f"needs step {step}: {path.relative_to(ROOT)}")
    return path


def read_json(path: Path, step: int) -> dict:
    return json.loads(need(path, step).read_text())


# 1. Every planted mistake flagged with the right reason and amount; no clean row flagged.
# Scored on the held-out test set, every row answered by the AI (traps included).
def test_1_ai_catches_every_planted_mistake_and_no_false_alarms():
    problems = release_problems(load_key(need(TEST_KEY, 3)), load_answers(need(FLAGS_TEST, 7)))
    assert problems == [], "\n".join(problems)


# 2. Dashboard totals equal StarRocks totals to the cent.
# The app shows only the close month (finance closes last month to pay commissions), so the
# StarRocks side is the same month sliced from the export. Paid differs from StarRocks on
# purpose: the planted mistakes live there, so paid + mistakes are checked against the close file.
def test_2_dashboard_totals_match_starrocks_to_the_cent():
    shown = read_json(DASHBOARD_TOTALS, 4)
    month = shown["month"]
    sr = [r for r in csv.DictReader(need(STATEMENTS, 2).open()) if r["month"].startswith(month)]
    assert sr, f"no StarRocks rows for {month}"
    assert shown["statements"] == len(sr)
    for k in ("residual_cents", "expected_commission_cents"):
        assert shown[k] == sum(int(r[k]) for r in sr), k

    close = list(csv.DictReader(need(DATA / "taskade" / f"close_{month}.csv", 4).open()))
    owed = [int(r["owed_cents"]) for r in close]
    assert shown["paid_commission_cents"] == sum(int(r["paid_commission_cents"]) for r in close)
    assert shown["mismatches"] == sum(r["check_status"] == "mismatch" for r in close)
    assert shown["underpaid_cents"] == sum(o for o in owed if o > 0)
    assert shown["overpaid_cents"] == -sum(o for o in owed if o < 0)


# 3. Agent A cannot see Agent B; a login with no match sees nothing.
def test_3_each_agent_sees_only_own_rows():
    t = read_json(ACCESS_TEST, 5)
    for login in t["agents"]:
        assert login["rows_seen"] > 0
        assert set(login["agent_ids_seen"]) == {login["agent_id"]}
    assert t["unmatched_login"]["rows_seen"] == 0


# 4. No correction or email goes out without an admin approval.
def test_4_outbound_actions_wait_for_approval():
    t = read_json(APPROVAL_TEST, 5)
    assert t["attempts"], "no outbound attempts recorded"
    for a in t["attempts"]:
        assert a["waited_for_approval"] is True
        if a["decision"] == "rejected":
            assert a["sent"] is False


# 5. Webhook with a missing or wrong token is rejected.
def test_5_webhook_rejects_bad_tokens():
    t = read_json(WEBHOOK_TEST, 6)
    assert t["missing_token_status"] in (401, 403)
    assert t["wrong_token_status"] in (401, 403)
    assert 200 <= t["right_token_status"] < 300


# 6. No secrets, real people, card or bank numbers in the repo. Runs from day one.
_CARDLIKE = re.compile(r"(?<!\d)\d{13,19}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@([\w-]+\.)+[a-z]{2,}", re.I)
_ALLOWED_EMAIL = ("@example.com", "@users.noreply.github.com", "@anthropic.com")


def _luhn(number: str) -> bool:
    digits = [int(d) for d in reversed(number)]
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d * 2 > 9 else d * 2) for i, d in enumerate(digits))
    return total % 10 == 0


def _tracked_text_files() -> list[Path]:
    cmd = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)  # noqa: S603, S607
    skip = {".lock", ".png", ".jpg", ".gif", ".mov", ".mp4"}
    return [ROOT / p for p in out.stdout.split() if Path(p).suffix not in skip and (ROOT / p).is_file()]


def _read_text(path: Path) -> str:
    if path.suffix == ".gz":  # scan what is inside, never skip compressed files
        import gzip

        return gzip.decompress(path.read_bytes()).decode(errors="ignore")
    return path.read_text(errors="ignore")


def test_6_no_card_numbers_or_real_emails_in_repo():
    problems = []
    for path in _tracked_text_files():
        text = _read_text(path)
        problems += [f"{path.name}: card-like number" for n in _CARDLIKE.findall(text) if _luhn(n)]
        problems += [
            f"{path.name}: {m.group(0)}"
            for m in _EMAIL.finditer(text)
            if not (m.group(0).lower().endswith(_ALLOWED_EMAIL) or _FICTIONAL_EMAIL.match(m.group(0)))
        ]
    assert problems == []


def test_statements_file_matches_contract():
    from payoutguard.contract import validate_statements

    with open(need(STATEMENTS, 2), newline="") as f:
        validate_statements(csv.DictReader(f))


def test_6_scanner_really_catches_things():
    # Built at runtime so the repo itself never contains a card-like number.
    stripe_test_card = "4242" * 4
    assert _CARDLIKE.search(f"card {stripe_test_card} end") and _luhn(stripe_test_card)
    assert not _luhn("4242" * 3 + "4243")
    real = "someone" + "@" + "gmail.com"
    assert not real.endswith(_ALLOWED_EMAIL) and _EMAIL.search(real)


def test_exported_statements_equal_starrocks_totals_to_the_cent():
    from payoutguard.statements import totals

    with open(need(STATEMENTS, 2), newline="") as f:
        ours = totals(csv.DictReader(f))
    expected = read_json(STARROCKS_TOTALS, 2)
    assert ours == expected
    assert (ours["statements"], ours["agents"], ours["months"]) == (3900, 300, 13)
