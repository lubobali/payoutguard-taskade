"""Data contract for monthly residual statements (one row per agent per month).

All money is integer cents. The same reason codes are used by the planter, the answer key,
the AI flags in Taskade and the scorer.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

COLUMNS: tuple[str, ...] = (
    "statement_id",
    "agent_id",
    "agent_name",
    "agent_email",
    "month",
    "merchant_count",
    "txn_count",
    "sales_cents",
    "net_cents",
    "residual_cents",
    "split_bps",
    "expected_commission_cents",
    "paid_commission_cents",
)

# What the payout system actually used: the evidence the AI reads.
PAID_COLUMNS: tuple[str, ...] = (
    *COLUMNS,
    "paid_split_bps",
    "paid_merchant_count",
    "deduction_cents",
    "deduction_memo",
)

INTEGER_COLUMNS = (
    "agent_id",
    "merchant_count",
    "txn_count",
    "sales_cents",
    "net_cents",
    "residual_cents",
    "split_bps",
    "expected_commission_cents",
    "paid_commission_cents",
)

REASONS: frozenset[str] = frozenset(
    {"wrong_split", "missing_merchant", "duplicate_chargeback", "unlisted_fee", "rounding", "overpaid"}
)

NO_ERROR = "no_error"
LABELS: frozenset[str] = REASONS | {NO_ERROR}

_INT = re.compile(r"^-?\d+$")
_FICTIONAL_EMAIL = re.compile(r"^[\w.+-]+@((example\.com)|([\w-]+\.)*example)$", re.I)
_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class ContractError(ValueError):
    """Raised with every problem found, not just the first one."""


def _row_problems(i: int, row: Mapping[str, str]) -> list[str]:
    missing = [c for c in COLUMNS if c not in row]
    if missing:
        return [f"row {i}: missing columns {', '.join(missing)}"]
    problems = [
        f"row {i}: {c} must be integer cents/number, got {row[c]!r}"
        for c in INTEGER_COLUMNS
        if not _INT.match(str(row[c]).strip())
    ]
    if not _MONTH.match(str(row["month"]).strip()):
        problems.append(f"row {i}: month must be YYYY-MM, got {row['month']!r}")
    if not _FICTIONAL_EMAIL.match(str(row["agent_email"]).strip()):
        problems.append(
            f"row {i}: agent_email must use example.com or a .example domain (fictional data only)"
        )
    split = str(row["split_bps"]).strip()
    if _INT.match(split) and not 0 <= int(split) <= 10_000:
        problems.append(f"row {i}: split_bps must be 0..10000, got {split}")
    return problems


def validate_statements(rows: Iterable[Mapping[str, str]]) -> None:
    problems: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows, start=1):
        problems.extend(_row_problems(i, row))
        sid = str(row.get("statement_id", "")).strip()
        if sid in seen:
            problems.append(f"row {i}: duplicate statement_id {sid}")
        seen.add(sid)
    if problems:
        raise ContractError("\n".join(problems))
