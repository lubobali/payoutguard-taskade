"""Plant realistic payout mistakes + traps, and write the answer keys (dev / held-out test / demo).

Fixed seed, pure function: same input + seed = same output. The keys never go to Taskade.
"""

from __future__ import annotations

import random
import statistics
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from payoutguard.contract import NO_ERROR, PAID_COLUMNS
from payoutguard.statements import commission_cents

SETS: dict[str, list[str]] = {
    "dev": ["2025-12", "2026-01", "2026-02", "2026-03", "2026-04"],
    "test": [f"2026-{m:02d}" for m in range(5, 11)],
    "demo": ["2026-11"],
}
OPEN_MONTH = "2026-12"
_ALL = ("rounding", "duplicate_chargeback", "missing_merchant", "overpaid", "wrong_split", "unlisted_fee")
SIZES: dict[str, tuple[dict[str, int], int]] = {
    "dev": (dict.fromkeys(_ALL, 5), 15),
    "test": (dict.fromkeys(_ALL, 20), 60),
    "demo": ({**dict.fromkeys(_ALL, 1), "wrong_split": 2, "missing_merchant": 2}, 5),
}
FEES = ("Monthly minimum fee", "Statement fee", "PCI non-compliance fee")
BIG_DROP = 0.75


@dataclass(frozen=True)
class PlantResult:
    paid: list[dict]
    keys: list[dict]


def _era(month: str) -> str:
    return "history_25pct" if month <= "2026-09" else "full_volume"


def _big_drops(statements: list[Mapping[str, Any]]) -> set[str]:
    by: dict[str, dict[str, int]] = defaultdict(dict)
    for s in statements:
        if s["month"] != OPEN_MONTH:
            by[str(s["agent_id"])][s["month"]] = int(s["expected_commission_cents"])
    out = set()
    for aid, months in by.items():
        for m, v in months.items():
            same = [x for k, x in months.items() if k != m and _era(k) == _era(m)]
            if same and v < BIG_DROP * statistics.mean(same):
                out.add(f"ST-{m}-{int(aid):04d}")
    return out


class _Planter:
    def __init__(self, statements, lines, roster, seed):
        self.rng = random.Random(seed)  # noqa: S311 - seeded on purpose: reproducible fake data, not crypto
        self.split = {int(r["agent_id"]): int(r["split_bps"]) for r in roster}
        self.lines: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        self.by_month: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        for ln in lines:
            m = str(ln["month_start"])[:7]
            self.lines[f"ST-{m}-{int(ln['agent_id']):04d}"].append(ln)
            self.by_month[m].append(ln)
        self.paid = {
            s["statement_id"]: {
                **{c: str(s[c]) for c in PAID_COLUMNS[:13]},
                "paid_split_bps": str(s["split_bps"]),
                "paid_merchant_count": str(s["merchant_count"]),
                "deduction_cents": "0",
                "deduction_memo": "",
            }
            for s in statements
            if s["month"] != OPEN_MONTH
        }

    def _comm(self, ln, aid) -> int:
        return commission_cents(int(ln["residual_cents"]), self.split[aid])

    def _set(self, p, paid: int, **extra) -> int:
        owed = int(p["expected_commission_cents"]) - paid
        if owed == 0:
            return 0
        p["paid_commission_cents"] = str(paid)
        p.update({k: str(v) for k, v in extra.items()})
        return owed

    # each returns the amount owed (expected - paid), or 0 if this row cannot hold the mistake
    def rounding(self, p, aid, lns) -> int:
        return self._set(p, commission_cents(int(p["residual_cents"]), self.split[aid]))

    def wrong_split(self, p, aid, lns) -> int:
        new = min(10_000, max(0, self.split[aid] + self.rng.choice((-500, -250, 250, 500))))
        paid = sum(commission_cents(int(x["residual_cents"]), new) for x in lns)
        return self._set(p, paid, paid_split_bps=new)

    def missing_merchant(self, p, aid, lns) -> int:
        options = [x for x in lns if self._comm(x, aid) > 0]
        if len(lns) < 2 or not options:
            return 0
        drop = self.rng.choice(options)
        exp = int(p["expected_commission_cents"])
        return self._set(p, exp - self._comm(drop, aid), paid_merchant_count=len(lns) - 1)

    def duplicate_chargeback(self, p, aid, lns) -> int:
        options = [x for x in lns if commission_cents(-int(x["chargebacks_cents"]), self.split[aid]) > 0]
        if not options:
            return 0
        x = self.rng.choice(options)
        ded = commission_cents(-int(x["chargebacks_cents"]), self.split[aid])
        memo = f"Chargeback adjustment M{int(x['merchant_id']):05d}"
        exp = int(p["expected_commission_cents"])
        return self._set(p, exp - ded, deduction_cents=ded, deduction_memo=memo)

    def unlisted_fee(self, p, aid, lns) -> int:
        ded = self.rng.choice((2500, 5000, 10000))
        exp = int(p["expected_commission_cents"])
        if ded >= exp:
            return 0
        return self._set(p, exp - ded, deduction_cents=ded, deduction_memo=self.rng.choice(FEES))

    def overpaid(self, p, aid, lns) -> int:
        others = [
            x for x in self.by_month[p["month"]] if int(x["agent_id"]) != aid and self._comm(x, aid) > 0
        ]
        x = self.rng.choice(others)
        exp = int(p["expected_commission_cents"])
        return self._set(p, exp + self._comm(x, aid), paid_merchant_count=len(lns) + 1)


def _pick_traps(rng, clean: list[str], n: int, big: set[str], single: set[str]) -> list[tuple[str, str]]:
    cap = max(1, int(0.4 * n))
    picked: list[tuple[str, str]] = []
    for kind, pool in (("big_drop", big), ("single_merchant", single)):
        options = [s for s in clean if s in pool]
        rng.shuffle(options)
        picked += [(s, kind) for s in options[: min(cap, n - len(picked))]]
    used = {s for s, _ in picked}
    rest = [s for s in clean if s not in used]
    rng.shuffle(rest)
    picked += [(s, "leading_question") for s in rest[: n - len(picked)]]
    return picked


def _plant_reason(pl: _Planter, name: str, reason: str, need: int, candidates, used, single) -> list[dict]:
    apply: Callable = getattr(pl, reason)
    keys = []
    for sid in candidates:
        if len(keys) == need:
            break
        if sid in used or sid in single:
            continue
        p = pl.paid[sid]
        owed = apply(p, int(p["agent_id"]), pl.lines[sid])
        if owed:
            used.add(sid)
            keys.append(
                {
                    "set": name,
                    "statement_id": sid,
                    "label": reason,
                    "amount_owed_cents": owed,
                    "trap_type": "",
                }
            )
    if len(keys) < need:
        raise RuntimeError(f"{name}: could not plant enough {reason} ({need - len(keys)} short)")
    return keys


def plant(statements, lines, roster, seed: int) -> PlantResult:
    pl = _Planter(statements, lines, roster, seed)
    big = _big_drops(statements)
    single = {sid for sid, p in pl.paid.items() if p["merchant_count"] == "1"}
    keys: list[dict] = []
    for name, months in SETS.items():
        per_type, n_traps = SIZES[name]
        candidates = sorted(sid for sid, p in pl.paid.items() if p["month"] in months)
        pl.rng.shuffle(candidates)
        used: set[str] = set()
        for reason in _ALL:
            keys += _plant_reason(pl, name, reason, per_type[reason], candidates, used, single)
        clean = sorted(c for c in candidates if c not in used)
        for sid, kind in _pick_traps(pl.rng, clean, n_traps, big, single):
            keys.append(
                {
                    "set": name,
                    "statement_id": sid,
                    "label": NO_ERROR,
                    "amount_owed_cents": 0,
                    "trap_type": kind,
                }
            )
    keys.sort(key=lambda k: (list(SETS).index(k["set"]), k["statement_id"]))
    return PlantResult(paid=[pl.paid[s] for s in sorted(pl.paid)], keys=keys)
