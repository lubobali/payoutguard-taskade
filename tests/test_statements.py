import pytest

from payoutguard.contract import validate_statements
from payoutguard.statements import RosterError, build_statements, commission_cents, totals

ROSTER = [
    {
        "agent_id": 54,
        "agent_name": "Sofia",
        "agent_email": "agent0054@agents.pennyperfect.example",
        "split_bps": 4000,
    },
    {
        "agent_id": 121,
        "agent_name": "Zoe",
        "agent_email": "agent0121@agents.pennyperfect.example",
        "split_bps": 3250,
    },
]


def line(agent_id, merchant_id, residual, month="2026-12-01", split=None, **over):
    split = split if split is not None else {54: 4000, 121: 3250}[agent_id]
    base = {
        "month_start": month,
        "merchant_id": merchant_id,
        "agent_id": agent_id,
        "txn_count": 10,
        "sales_cents": 100_000,
        "net_cents": 3_000,
        "residual_cents": residual,
        "commission_cents": commission_cents(residual, split),
    }
    base.update(over)
    return base


@pytest.mark.parametrize(
    ("residual", "bps", "expected"),
    [
        (1000, 4000, 400),
        (1, 5000, 1),
        (3, 3250, 1),
        (5, 3000, 2),
        (-5, 3000, -2),
        (0, 4000, 0),
        (-1, 5000, -1),
    ],
)
def test_commission_rounds_half_away_from_zero_like_starrocks(residual, bps, expected):
    assert commission_cents(residual, bps) == expected


def test_per_merchant_rounding_is_kept():
    # two merchants each 0.5 cent -> rounds to 1 each = 2. Rounding the sum (1.0) would give 1.
    rows = build_statements(
        [line(54, 1, 1, split=5000), line(54, 2, 1, split=5000)], [dict(ROSTER[0], split_bps=5000)]
    )
    assert rows[0]["expected_commission_cents"] == 2


def test_builds_one_statement_per_agent_month():
    lines = [line(54, 1, 1000), line(54, 2, 2000), line(121, 3, 500), line(54, 1, 700, month="2026-11-01")]
    rows = build_statements(lines, ROSTER)
    assert [r["statement_id"] for r in rows] == ["ST-2026-11-0054", "ST-2026-12-0054", "ST-2026-12-0121"]
    dec = rows[1]
    assert dec["merchant_count"] == 2 and dec["txn_count"] == 20 and dec["residual_cents"] == 3000
    assert dec["expected_commission_cents"] == dec["paid_commission_cents"] == 1200
    assert dec["split_bps"] == 4000 and dec["month"] == "2026-12"
    validate_statements(rows)


def test_agent_missing_from_roster_is_an_error():
    with pytest.raises(RosterError, match="999"):
        build_statements([line(54, 1, 10), dict(line(54, 2, 10), agent_id=999)], ROSTER)


def test_roster_split_must_match_what_starrocks_paid():
    bad = line(54, 1, 1000, split=4500)  # StarRocks paid at 45%, roster says 40%
    with pytest.raises(RosterError, match="split"):
        build_statements([bad], ROSTER)


def test_totals_match_sum_of_statements():
    rows = build_statements([line(54, 1, 1000), line(121, 3, 500)], ROSTER)
    t = totals(rows)
    assert t == {
        "statements": 2,
        "agents": 2,
        "months": 1,
        "sales_cents": 200_000,
        "residual_cents": 1500,
        "paid_commission_cents": 400 + commission_cents(500, 3250),
    }
