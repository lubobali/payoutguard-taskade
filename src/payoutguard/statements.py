"""Roll StarRocks merchant-month lines up into one residual statement per agent per month."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any


class RosterError(ValueError):
    pass


def commission_cents(residual_cents: int, split_bps: int) -> int:
    """Same rule as the StarRocks view: per merchant, round half away from zero, integer cents."""
    if residual_cents >= 0:
        return (residual_cents * split_bps * 2 + 10_000) // 20_000
    return -((-residual_cents * split_bps * 2 + 10_000) // 20_000)


def _month(value: Any) -> str:
    return str(value)[:7]


def build_statements(lines: Iterable[Mapping[str, Any]], roster: Iterable[Mapping[str, Any]]) -> list[dict]:
    contracts = {int(r["agent_id"]): r for r in roster}
    groups: dict[tuple[str, int], list[Mapping[str, Any]]] = defaultdict(list)
    for ln in lines:
        aid = int(ln["agent_id"])
        if aid not in contracts:
            raise RosterError(f"agent {aid} has earnings but no contract in the roster")
        split = int(contracts[aid]["split_bps"])
        if commission_cents(int(ln["residual_cents"]), split) != int(ln["commission_cents"]):
            raise RosterError(
                f"agent {aid} merchant {ln['merchant_id']} {_month(ln['month_start'])}: StarRocks commission "
                f"does not match roster split {split} bps"
            )
        groups[(_month(ln["month_start"]), aid)].append(ln)

    out = []
    for (month, aid), lns in sorted(groups.items()):
        c = contracts[aid]
        commission = sum(int(x["commission_cents"]) for x in lns)
        out.append(
            {
                "statement_id": f"ST-{month}-{aid:04d}",
                "agent_id": aid,
                "agent_name": c["agent_name"],
                "agent_email": c["agent_email"],
                "month": month,
                "merchant_count": len({x["merchant_id"] for x in lns}),
                "txn_count": sum(int(x["txn_count"]) for x in lns),
                "sales_cents": sum(int(x["sales_cents"]) for x in lns),
                "net_cents": sum(int(x["net_cents"]) for x in lns),
                "residual_cents": sum(int(x["residual_cents"]) for x in lns),
                "split_bps": int(c["split_bps"]),
                "expected_commission_cents": commission,
                "paid_commission_cents": commission,
            }
        )
    return out


def totals(statements: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    rows = list(statements)
    return {
        "statements": len(rows),
        "agents": len({r["agent_id"] for r in rows}),
        "months": len({r["month"] for r in rows}),
        "sales_cents": sum(int(r["sales_cents"]) for r in rows),
        "residual_cents": sum(int(r["residual_cents"]) for r in rows),
        "paid_commission_cents": sum(int(r["paid_commission_cents"]) for r in rows),
    }
