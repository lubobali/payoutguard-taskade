"""Deterministic checker: recompute every commission from the merchant lines and the contract, to the cent.

Code finds the cents; the AI explains them. This never reads the paid row's own `expected` column.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from payoutguard.statements import commission_cents


def expected_by_statement(
    lines: Iterable[Mapping[str, Any]], roster: Iterable[Mapping[str, Any]]
) -> dict[str, int]:
    split = {int(r["agent_id"]): int(r["split_bps"]) for r in roster}
    out: dict[str, int] = defaultdict(int)
    for ln in lines:
        aid = int(ln["agent_id"])
        sid = f"ST-{str(ln['month_start'])[:7]}-{aid:04d}"
        out[sid] += commission_cents(int(ln["residual_cents"]), split[aid])
    return dict(out)


def find_mismatches(
    paid_rows: Iterable[Mapping[str, Any]],
    lines: Iterable[Mapping[str, Any]],
    roster: Iterable[Mapping[str, Any]],
) -> list[dict]:
    expected = expected_by_statement(lines, roster)
    out = []
    for p in paid_rows:
        exp = expected[p["statement_id"]]
        paid = int(p["paid_commission_cents"])
        if paid != exp:
            out.append(
                {
                    "statement_id": p["statement_id"],
                    "expected_cents": exp,
                    "paid_cents": paid,
                    "owed_cents": exp - paid,
                    "paid_split_bps": p.get("paid_split_bps"),
                    "contract_split_bps": p.get("split_bps"),
                    "paid_merchant_count": p.get("paid_merchant_count"),
                    "merchant_count": p.get("merchant_count"),
                    "deduction_cents": p.get("deduction_cents"),
                    "deduction_memo": p.get("deduction_memo"),
                }
            )
    return out
