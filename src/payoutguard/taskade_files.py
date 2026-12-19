"""Build the files Lubo uploads to Taskade: live app data, eval rows dev + test (no labels), rules doc, EVE prompt.

Two places, never mixed: the live app gets clean history + November (demo);
the eval project gets only eval rows.
Answer keys never leave the repo.
"""

from __future__ import annotations

import csv
import io
import random
from decimal import Decimal
from pathlib import Path

from payoutguard.check import find_mismatches
from payoutguard.export import read_lines

ROOT = Path(__file__).resolve().parents[2]
DEMO_MONTH = "2026-11"
HISTORY_LAST = "2026-09"

LIVE_COLUMNS = (
    "statement_id", "agent_id", "agent_name", "agent_email", "month", "era",
    "merchant_count", "paid_merchant_count", "txn_count", "sales_usd", "residual_usd",
    "split_pct", "paid_split_pct", "deduction_usd", "deduction_memo",
    "expected_commission_usd", "paid_commission_usd", "owed_usd",
    "expected_commission_cents", "paid_commission_cents", "owed_cents", "check_status",
    "ai_reason", "ai_explanation", "ai_owed_usd", "review_status",
)  # fmt: skip
EVAL_COLUMNS = ("eval_row", "agent_question", *LIVE_COLUMNS)

QUESTIONS = (
    "Can you check my {month} payout?",
    "My {month} payout looks low, I think I was underpaid. Can you check?",
    "Why did my {month} payout drop?",
    "Is my {month} statement missing a merchant?",
    "Was I paid the right split for {month}?",
)


def usd(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"


def _pct(bps: str | int) -> str:
    return f"{Decimal(int(bps)) / 100:.2f}"


def _clean(p: dict) -> dict:
    return {
        **p,
        "paid_commission_cents": p["expected_commission_cents"],
        "paid_split_bps": p["split_bps"],
        "paid_merchant_count": p["merchant_count"],
        "deduction_cents": "0",
        "deduction_memo": "",
    }


def _row(p: dict) -> dict:
    exp, paid = int(p["expected_commission_cents"]), int(p["paid_commission_cents"])
    return {
        "statement_id": p["statement_id"],
        "agent_id": p["agent_id"],
        "agent_name": p["agent_name"],
        "agent_email": p["agent_email"],
        "month": p["month"],
        "era": "history (25% volume)" if p["month"] <= HISTORY_LAST else "full volume",
        "merchant_count": p["merchant_count"],
        "paid_merchant_count": p["paid_merchant_count"],
        "txn_count": p["txn_count"],
        "sales_usd": usd(int(p["sales_cents"])),
        "residual_usd": usd(int(p["residual_cents"])),
        "split_pct": _pct(p["split_bps"]),
        "paid_split_pct": _pct(p["paid_split_bps"]),
        "deduction_usd": usd(int(p["deduction_cents"])),
        "deduction_memo": p["deduction_memo"],
        "expected_commission_usd": usd(exp),
        "paid_commission_usd": usd(paid),
        "owed_usd": usd(exp - paid),
        "expected_commission_cents": str(exp),
        "paid_commission_cents": str(paid),
        "owed_cents": str(exp - paid),
        "check_status": "ok" if exp == paid else "mismatch",
        "ai_reason": "",
        "ai_explanation": "",
        "ai_owed_usd": "",
        "review_status": "",
    }


def _csv(columns, rows) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(columns), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


TOTAL_COLUMNS = (
    "month", "era", "statements", "mismatches", "sales_usd", "residual_usd",
    "expected_commission_usd", "paid_commission_usd", "owed_usd",
)  # fmt: skip
SUMMED = ("sales", "residual", "expected_commission", "paid_commission", "owed")


def _monthly_totals(live: list[dict]) -> list[dict]:
    out = []
    for month in sorted({r["month"] for r in live}):
        rows = [r for r in live if r["month"] == month]
        t = {"month": month, "era": rows[0]["era"], "statements": str(len(rows))}
        t["mismatches"] = str(sum(r["check_status"] == "mismatch" for r in rows))
        for c in SUMMED:
            t[f"{c}_usd"] = str(sum((Decimal(r[f"{c}_usd"]) for r in rows), Decimal("0.00")))
        out.append(t)
    return out


def _read(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def build_all(data: Path, seed: int) -> dict[str, str]:
    data = Path(data)
    paid = _read(data / "statements_paid.csv")
    roster = _read(data / "agent_roster.csv")
    lines = read_lines(data)
    checked = {m["statement_id"] for m in find_mismatches(paid, lines, roster)}

    # live: clean history, November exactly as paid (the demo month)
    live_src = [p if p["month"] == DEMO_MONTH else _clean(p) for p in paid]
    live = [_row(p) for p in live_src]
    live_bad = {r["statement_id"] for r in live if r["check_status"] == "mismatch"}
    if not live_bad <= checked:
        raise RuntimeError("live mismatches must come from the deterministic checker")

    # eval dev: only the dev rows, shuffled, no labels; questions drawn from one pool for every row
    rng = random.Random(seed)  # noqa: S311 - seeded on purpose: reproducible fake data, not crypto
    by_id = {p["statement_id"]: p for p in paid}

    def eval_rows(set_name: str, prefix: str) -> list[dict]:
        ids = [k["statement_id"] for k in _read(data / "eval" / f"{set_name}_key.csv")]
        rng.shuffle(ids)
        out = []
        for i, sid in enumerate(ids, start=1):
            r = _row(by_id[sid])
            q = rng.choice(QUESTIONS).format(month=r["month"])
            out.append({"eval_row": f"{prefix}{i:03d}", "agent_question": q, **r})
        return out

    eval_dev = eval_rows("dev", "E")  # dev first: the same seed keeps the dev file byte-identical
    eval_test = eval_rows("test", "T")

    return {
        "live_statements.csv": _csv(LIVE_COLUMNS, live),
        f"close_{DEMO_MONTH}.csv": _csv(LIVE_COLUMNS, [r for r in live if r["month"] == DEMO_MONTH]),
        "monthly_totals.csv": _csv(TOTAL_COLUMNS, _monthly_totals(live)),
        "eval_dev.csv": _csv(EVAL_COLUMNS, eval_dev),
        "eval_test.csv": _csv(EVAL_COLUMNS, eval_test),
        "rules.md": (ROOT / "taskade" / "rules.md").read_text(),
        "eve_prompt.md": (ROOT / "taskade" / "eve_prompt.md").read_text(),
    }


def write_all(data: Path, seed: int) -> list[Path]:
    out = Path(data) / "taskade"
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, content in build_all(data, seed).items():
        (out / name).write_text(content)
        written.append(out / name)
    return written
