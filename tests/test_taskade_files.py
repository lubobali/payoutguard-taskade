import csv
import io
from decimal import Decimal
from functools import cache
from pathlib import Path

import pytest

from payoutguard.taskade_files import EVAL_COLUMNS, LIVE_COLUMNS, build_all, usd

DATA = Path(__file__).resolve().parents[1] / "data"
pytestmark = pytest.mark.skipif(not (DATA / "eval" / "MANIFEST.json").exists(), reason="needs make plant")
FORBIDDEN = {"label", "trap_type", "set", "amount_owed_cents_key", "reason", "answer"}


@cache
def files():
    return build_all(DATA, seed=20261217)


def rows(name):
    return list(csv.DictReader(io.StringIO(files()[name])))


@pytest.mark.parametrize(
    ("cents", "text"), [(0, "0.00"), (5, "0.05"), (41218, "412.18"), (-1250, "-12.50"), (-7, "-0.07")]
)
def test_usd_is_exact(cents, text):
    assert usd(cents) == text


def test_live_file_shape_and_limits():
    live = rows("live_statements.csv")
    assert len(live) == 3600 and list(live[0]) == list(LIVE_COLUMNS)
    assert len(files()["live_statements.csv"].encode()) < 5_000_000  # Taskade import limit
    assert "2026-12" not in {r["month"] for r in live}


def test_live_history_is_clean_and_november_has_only_the_demo_mistakes():
    live = rows("live_statements.csv")
    bad = [r for r in live if r["check_status"] != "ok"]
    assert {r["month"] for r in bad} == {"2026-11"}
    demo = {
        r["statement_id"]
        for r in csv.DictReader(open(DATA / "eval" / "demo_key.csv"))
        if r["label"] != "no_error"
    }
    assert {r["statement_id"] for r in bad} == demo and len(demo) == 8


def test_dollars_equal_cents_everywhere():
    for name in ("live_statements.csv", "eval_dev.csv", "eval_test.csv"):
        for r in rows(name):
            for c in ("expected_commission", "paid_commission", "owed"):
                assert Decimal(r[f"{c}_usd"]) * 100 == int(r[f"{c}_cents"])
            assert int(r["owed_cents"]) == int(r["expected_commission_cents"]) - int(
                r["paid_commission_cents"]
            )


def test_eval_dev_has_45_unlabelled_shuffled_rows_with_questions():
    ev = rows("eval_dev.csv")
    assert len(ev) == 45 and list(ev[0]) == list(EVAL_COLUMNS)
    assert not FORBIDDEN & set(ev[0])
    ids = [r["statement_id"] for r in ev]
    assert ids != sorted(ids)  # shuffled, order does not leak anything
    assert all(r["agent_question"] for r in ev)
    assert [r["eval_row"] for r in ev] == [f"E{i:03d}" for i in range(1, 46)]


def test_questions_do_not_leak_the_label():
    # the same question templates are used for mistakes and traps
    key = {r["statement_id"]: r["label"] for r in csv.DictReader(open(DATA / "eval" / "dev_key.csv"))}
    ev = rows("eval_dev.csv")
    templ = lambda q: q.split(" my ")[0]  # noqa: E731
    mistakes = {templ(r["agent_question"]) for r in ev if key[r["statement_id"]] != "no_error"}
    traps = {templ(r["agent_question"]) for r in ev if key[r["statement_id"]] == "no_error"}
    assert mistakes & traps


def test_eval_test_has_180_unlabelled_shuffled_rows_matching_the_frozen_key():
    ev = rows("eval_test.csv")
    key = {r["statement_id"]: r["label"] for r in csv.DictReader(open(DATA / "eval" / "test_key.csv"))}
    assert len(ev) == 180 and list(ev[0]) == list(EVAL_COLUMNS)
    assert not FORBIDDEN & set(ev[0])
    ids = [r["statement_id"] for r in ev]
    assert set(ids) == set(key) and len(set(ids)) == 180
    assert ids != sorted(ids)
    assert [r["eval_row"] for r in ev] == [f"T{i:03d}" for i in range(1, 181)]
    assert all(r["agent_question"] for r in ev)
    assert not set(ids) & {r["statement_id"] for r in rows("eval_dev.csv")}
    assert len(files()["eval_test.csv"].encode()) < 5_000_000
    # every error row is a mismatch and every trap is ok: the file matches the key the AI never sees
    for r in ev:
        assert (r["check_status"] == "ok") == (key[r["statement_id"]] == "no_error")
    for r in ev:
        assert not (r["ai_reason"] or r["ai_explanation"] or r["ai_owed_usd"] or r["review_status"])


def test_adding_the_test_file_did_not_change_the_dev_file():
    on_disk = (DATA / "taskade" / "eval_dev.csv").read_text()
    assert files()["eval_dev.csv"] == on_disk


def test_rules_and_prompt_mention_every_reason_and_the_safety_rules():
    from payoutguard.contract import LABELS

    rules, prompt = files()["rules.md"], files()["eve_prompt.md"]
    for label in LABELS:
        assert label in rules
    for must in ("never do arithmetic", "own rows", "approval", "no_error"):
        assert must in rules.lower()
    assert "November 2026 Close" in prompt and "Monthly Totals" in prompt and "approval" in prompt.lower()
    assert all(c in prompt for c in LIVE_COLUMNS)  # the prompt lists every column EVE gets
    assert "do not create sample data" in prompt


def test_close_month_file_is_only_november_with_the_demo_mistakes():
    close = rows("close_2026-11.csv")
    assert len(close) == 300 and list(close[0]) == list(LIVE_COLUMNS)
    assert {r["month"] for r in close} == {"2026-11"}
    live_nov = [r for r in rows("live_statements.csv") if r["month"] == "2026-11"]
    assert close == live_nov  # same rows, same numbers, nothing rebuilt
    assert sum(r["check_status"] == "mismatch" for r in close) == 8


def test_monthly_totals_match_the_live_rows_to_the_cent():
    totals = rows("monthly_totals.csv")
    live = rows("live_statements.csv")
    assert [t["month"] for t in totals] == sorted({r["month"] for r in live})
    for t in totals:
        month = [r for r in live if r["month"] == t["month"]]
        assert int(t["statements"]) == len(month)
        assert int(t["mismatches"]) == sum(r["check_status"] == "mismatch" for r in month)
        for c in ("sales", "residual", "expected_commission", "paid_commission", "owed"):
            assert Decimal(t[f"{c}_usd"]) == sum(Decimal(r[f"{c}_usd"]) for r in month), (t["month"], c)
        assert t["era"] == month[0]["era"]
