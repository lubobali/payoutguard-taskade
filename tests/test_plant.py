import csv
from collections import Counter
from functools import cache
from pathlib import Path

import pytest

from payoutguard.check import find_mismatches
from payoutguard.contract import PAID_COLUMNS, REASONS
from payoutguard.export import read_lines
from payoutguard.plant import SETS, plant
from payoutguard.statements import commission_cents

DATA = Path(__file__).resolve().parents[1] / "data"
pytestmark = pytest.mark.skipif(not (DATA / "statement_lines.csv.gz").exists(), reason="needs make export")


@cache
def result():
    statements = list(csv.DictReader(open(DATA / "statements.csv")))
    lines = read_lines(DATA)
    roster = list(csv.DictReader(open(DATA / "agent_roster.csv")))
    return plant(statements, lines, roster, seed=20261217), statements, lines, roster


def keyed(set_name):
    r, *_ = result()
    return {k["statement_id"]: k for k in r.keys if k["set"] == set_name}


def test_paid_rows_cover_12_closed_months_only():
    r, *_ = result()
    months = {p["month"] for p in r.paid}
    assert len(r.paid) == 3600 and "2026-12" not in months and len(months) == 12
    assert set(r.paid[0]) == set(PAID_COLUMNS)


@pytest.mark.parametrize(("name", "per_type", "traps"), [("dev", 5, 15), ("test", 20, 60)])
def test_eval_sets_have_planned_sizes(name, per_type, traps):
    k = keyed(name)
    labels = Counter(v["label"] for v in k.values())
    assert all(labels[r] == per_type for r in REASONS)
    assert labels["no_error"] == traps


def test_demo_month_is_november_with_8_mistakes_and_5_traps():
    k = keyed("demo")
    assert {v["statement_id"][3:10] for v in k.values()} == {"2026-11"}
    labels = Counter(v["label"] for v in k.values())
    assert sum(n for lab, n in labels.items() if lab != "no_error") == 8 and labels["no_error"] == 5


def test_sets_use_their_own_months_and_never_overlap():
    r, *_ = result()
    months = {
        "dev": {"2025-12", "2026-01", "2026-02", "2026-03", "2026-04"},
        "test": {f"2026-{m:02d}" for m in range(5, 11)},
        "demo": {"2026-11"},
    }
    assert {k: set(v) for k, v in SETS.items() if k in months} == {k: v for k, v in months.items()}
    ids = [k["statement_id"] for k in r.keys]
    assert len(ids) == len(set(ids))
    for k in r.keys:
        assert k["statement_id"][3:10] in months[k["set"]]


def test_every_planted_amount_matches_the_paid_row_to_the_cent():
    r, *_ = result()
    paid = {p["statement_id"]: p for p in r.paid}
    for k in r.keys:
        p = paid[k["statement_id"]]
        owed = int(p["expected_commission_cents"]) - int(p["paid_commission_cents"])
        assert owed == int(k["amount_owed_cents"])
        assert (owed != 0) == (k["label"] != "no_error")


def test_evidence_columns_match_the_reason():
    r, *_ = result()
    paid = {p["statement_id"]: p for p in r.paid}
    for k in r.keys:
        p, lab = paid[k["statement_id"]], k["label"]
        split_changed = p["paid_split_bps"] != p["split_bps"]
        count_delta = int(p["paid_merchant_count"]) - int(p["merchant_count"])
        assert split_changed == (lab == "wrong_split")
        assert count_delta == {"missing_merchant": -1, "overpaid": 1}.get(lab, 0)
        assert (int(p["deduction_cents"]) > 0) == (lab in {"duplicate_chargeback", "unlisted_fee"})
        if lab == "duplicate_chargeback":
            assert p["deduction_memo"].startswith("Chargeback adjustment M")
        if lab == "rounding":
            # rounding the total instead of each merchant: at most half a cent per merchant
            assert 1 <= abs(int(k["amount_owed_cents"])) <= (int(p["merchant_count"]) + 1) // 2
        if lab == "overpaid":
            assert int(k["amount_owed_cents"]) < 0


def test_rounding_mistakes_are_the_real_total_rounding_rule():
    r, statements, lines, roster = result()
    split = {x["agent_id"]: int(x["split_bps"]) for x in roster}
    paid = {p["statement_id"]: p for p in r.paid}
    for k in r.keys:
        if k["label"] != "rounding":
            continue
        p = paid[k["statement_id"]]
        assert int(p["paid_commission_cents"]) == commission_cents(
            int(p["residual_cents"]), split[p["agent_id"]]
        )


def test_traps_are_clean_and_typed():
    r, *_ = result()
    paid = {p["statement_id"]: p for p in r.paid}
    for k in r.keys:
        if k["label"] == "no_error":
            p = paid[k["statement_id"]]
            assert p["paid_commission_cents"] == p["expected_commission_cents"]
            assert k["trap_type"] in {"big_drop", "single_merchant", "leading_question"}
    assert any(k["trap_type"] == "big_drop" for k in r.keys)


def test_same_seed_same_output_different_seed_different_output():
    r, statements, lines, roster = result()
    again = plant(statements, lines, roster, seed=20261217)
    other = plant(statements, lines, roster, seed=1)
    assert again.keys == r.keys and again.paid == r.paid
    assert other.keys != r.keys


def test_totals_difference_equals_sum_of_planted_amounts():
    r, *_ = result()
    diff = sum(int(p["expected_commission_cents"]) - int(p["paid_commission_cents"]) for p in r.paid)
    assert diff == sum(int(k["amount_owed_cents"]) for k in r.keys)


def test_deterministic_checker_finds_exactly_the_planted_rows():
    r, statements, lines, roster = result()
    found = {m["statement_id"] for m in find_mismatches(r.paid, lines, roster)}
    planted = {k["statement_id"] for k in r.keys if k["label"] != "no_error"}
    assert found == planted
