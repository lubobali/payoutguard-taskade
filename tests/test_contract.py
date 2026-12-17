import pytest

from payoutguard.contract import COLUMNS, REASONS, ContractError, validate_statements


def row(**over):
    base = {
        "statement_id": "ST-2026-12-0054",
        "agent_id": "54",
        "agent_name": "Sofia Example",
        "agent_email": "agent0054@example.com",
        "month": "2026-12",
        "merchant_count": "17",
        "txn_count": "41230",
        "sales_cents": "512345678",
        "net_cents": "1234567",
        "residual_cents": "987654",
        "split_bps": "4000",
        "expected_commission_cents": "395062",
        "paid_commission_cents": "395062",
    }
    base.update(over)
    return base


def test_reason_codes_are_fixed():
    assert REASONS == {
        "wrong_split",
        "missing_merchant",
        "duplicate_chargeback",
        "unlisted_fee",
        "rounding",
        "overpaid",
    }


def test_valid_rows_pass():
    validate_statements([row(), row(statement_id="ST-2026-12-0055", agent_id="55")])


def test_missing_column_fails():
    bad = row()
    del bad["paid_commission_cents"]
    with pytest.raises(ContractError, match="paid_commission_cents"):
        validate_statements([bad])


@pytest.mark.parametrize("value", ["12.50", "1e3", "abc", ""])
def test_money_must_be_integer_cents(value):
    with pytest.raises(ContractError, match="sales_cents"):
        validate_statements([row(sales_cents=value)])


def test_negative_cents_allowed():
    validate_statements([row(net_cents="-2500")])


def test_duplicate_statement_id_fails():
    with pytest.raises(ContractError, match="duplicate"):
        validate_statements([row(), row()])


@pytest.mark.parametrize("value", ["2026-13", "2026-1", "Dec 2026"])
def test_month_format(value):
    with pytest.raises(ContractError, match="month"):
        validate_statements([row(month=value)])


def test_email_must_be_fictional_domain():
    with pytest.raises(ContractError, match="example.com"):
        validate_statements([row(agent_email="someone" + "@" + "gmail.com")])


def test_split_bps_range():
    with pytest.raises(ContractError, match="split_bps"):
        validate_statements([row(split_bps="10001")])


def test_reports_every_problem_at_once():
    with pytest.raises(ContractError) as err:
        validate_statements([row(sales_cents="x", month="bad")])
    assert "sales_cents" in str(err.value) and "month" in str(err.value)


def test_columns_order_is_stable():
    assert COLUMNS[0] == "statement_id" and COLUMNS[-1] == "paid_commission_cents"


def test_reserved_example_domain_allowed():
    validate_statements([row(agent_email="agent0054@agents.pennyperfect.example")])


def test_lookalike_domain_rejected():
    with pytest.raises(ContractError, match="agent_email"):
        validate_statements([row(agent_email="x@example.com." + "evil.io")])
