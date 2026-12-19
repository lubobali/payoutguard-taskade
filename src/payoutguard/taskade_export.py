"""Read the AI's answers back from Taskade (CSV export or API rows), exactly.

Taskade's CSV export puts a ' before any cell that starts with =, +, - or @ (spreadsheet formula guard),
so a negative amount comes back as '-395.15. Money is turned into integer cents with Decimal, never float.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import NamedTuple

from payoutguard.contract import LABELS, NO_ERROR

FLAG_COLUMNS = ("statement_id", "reason", "amount_owed_cents", "explanation")


class Flag(NamedTuple):
    statement_id: str
    reason: str
    cents: int
    explanation: str


def to_cents(text: str) -> int:
    raw = text.strip().lstrip("'").replace("$", "").replace(",", "")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValueError(f"not an amount: {text!r}") from None
    cents = value * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"more than 2 decimals: {text!r}")
    return int(cents)


def _sid(row: Mapping[str, str]) -> str:
    return (row.get("statement_id") or row.get("text") or "").strip()


def read_flags(rows: Iterable[Mapping[str, str]]) -> tuple[list[Flag], list[str]]:
    flags: list[Flag] = []
    unanswered: list[str] = []
    seen: set[str] = set()
    for row in rows:
        sid = _sid(row)
        if not sid or set(row) <= {"text"}:  # blank task, or the project's title task (no fields)
            continue
        if sid in seen:
            raise ValueError(f"duplicate statement in export: {sid}")
        seen.add(sid)
        reason = (row.get("ai_reason") or "").strip()
        if not reason:
            unanswered.append(sid)
            continue
        if reason not in LABELS:
            raise ValueError(f"{sid}: unknown reason {reason!r}")
        amount = (row.get("ai_owed_usd") or "").strip()
        cents = 0 if reason == NO_ERROR and not amount.lstrip("'") else to_cents(amount)
        flags.append(Flag(sid, reason, cents, (row.get("ai_explanation") or "").strip()))
    return flags, unanswered


def write_flags(flags: Iterable[Flag], path: Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FLAG_COLUMNS)
        w.writerows(flags)
