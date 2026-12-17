import csv
import json

import pytest

from payoutguard.config import Settings
from payoutguard.export import LINES_SQL, ROSTER_SQL, TOTALS_SQL, ExportMismatch, export_all
from payoutguard.statements import commission_cents

ROSTER = [
    {
        "agent_id": 54,
        "agent_name": "Sofia",
        "agent_email": "a54@agents.pennyperfect.example",
        "split_bps": 4000,
    }
]
LINES = [
    {
        "month_start": "2026-12-01",
        "merchant_id": m,
        "agent_id": 54,
        "txn_count": 5,
        "sales_cents": 1000,
        "net_cents": 50,
        "residual_cents": r,
        "commission_cents": commission_cents(r, 4000),
    }
    for m, r in [(1, 1001), (2, 333)]
]


def fake_run(totals):
    def run(sql, settings):
        return {LINES_SQL: LINES, TOTALS_SQL: [totals]}[sql]

    return run


GOOD_TOTALS = {
    "statements": 1,
    "agents": 1,
    "months": 1,
    "sales_cents": 2000,
    "residual_cents": 1334,
    "paid_commission_cents": commission_cents(1001, 4000) + commission_cents(333, 4000),
}


def test_export_writes_files_and_totals_match(tmp_path):
    (tmp_path / "agent_roster.csv").write_text(
        "agent_id,agent_name,agent_email,split_bps\n54,Sofia,a54@agents.pennyperfect.example,4000\n"
    )
    t = export_all(Settings.from_env({}), tmp_path, run=fake_run(GOOD_TOTALS))
    assert t == GOOD_TOTALS
    rows = list(csv.DictReader(open(tmp_path / "statements.csv")))
    assert len(rows) == 1 and rows[0]["statement_id"] == "ST-2026-12-0054"
    assert json.loads((tmp_path / "starrocks_totals.json").read_text()) == GOOD_TOTALS
    from payoutguard.export import read_lines

    assert len(read_lines(tmp_path)) == 2


def test_export_refuses_when_totals_differ_by_one_cent(tmp_path):
    (tmp_path / "agent_roster.csv").write_text(
        "agent_id,agent_name,agent_email,split_bps\n54,Sofia,a54@agents.pennyperfect.example,4000\n"
    )
    bad = dict(GOOD_TOTALS, residual_cents=GOOD_TOTALS["residual_cents"] + 1)
    with pytest.raises(ExportMismatch, match="residual_cents"):
        export_all(Settings.from_env({}), tmp_path, run=fake_run(bad))
    assert not (tmp_path / "statements.csv").exists()  # nothing half-written


def test_queries_only_read_the_finance_secure_view_and_are_select_only():
    from payoutguard.starrocks import check_select_only

    for sql in (LINES_SQL, TOTALS_SQL):
        check_select_only(sql)
        assert "pp_secure.sv_fin_earnings" in sql
    check_select_only(ROSTER_SQL)
