"""Score the AI's answers against an answer key of planted mistakes and traps.

Rules are fixed in PLAN.md (Steps 1 and 3) so the goalposts cannot move:
- every planted mistake must be caught (recall 100%), traps must stay `no_error` (0 false alarms);
- wrong reasons and wrong dollar amounts are reported, with 95% Wilson intervals.
"""

from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from payoutguard.contract import LABELS, NO_ERROR

KeyRow = tuple[str, int | None]


@dataclass(frozen=True)
class EvalResult:
    planted: int
    flagged: int
    caught: int
    missed: list[str] = field(default_factory=list)
    false_alarms: list[str] = field(default_factory=list)
    wrong_reason: list[tuple[str, str, str]] = field(default_factory=list)
    wrong_amount: list[tuple[str, int, int | None]] = field(default_factory=list)
    traps: int = 0
    traps_quiet: int = 0
    unanswered_traps: list[str] = field(default_factory=list)

    @property
    def recall(self) -> float:
        return self.caught / self.planted if self.planted else 1.0

    @property
    def precision(self) -> float:
        return self.caught / self.flagged if self.flagged else 1.0

    @property
    def reason_accuracy(self) -> float:
        return (self.caught - len(self.wrong_reason)) / self.caught if self.caught else 1.0

    @property
    def right_reasons(self) -> int:
        return self.caught - len(self.wrong_reason)


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def _normalise_key(answer_key: Mapping[str, str | KeyRow]) -> dict[str, KeyRow]:
    out = {sid: (v, None) if isinstance(v, str) else v for sid, v in answer_key.items()}
    _check_labels((label for label, _ in out.values()), "answer key")
    return out


def _check_labels(labels: Iterable[str], where: str) -> None:
    unknown = sorted(set(labels) - LABELS)
    if unknown:
        raise ValueError(f"unknown reason code(s) in {where}: {', '.join(unknown)}")


def _collect(answers: Iterable[tuple]) -> tuple[dict[str, set[str]], dict[str, int | None]]:
    reasons: dict[str, set[str]] = defaultdict(set)
    amounts: dict[str, int | None] = {}
    for ans in answers:
        sid, reason = ans[0], ans[1]
        reasons[sid].add(reason)
        if reason != NO_ERROR:
            amounts[sid] = ans[2] if len(ans) > 2 else None
    _check_labels({r for rs in reasons.values() for r in rs}, "flags")
    return reasons, amounts


def score(answer_key: Mapping[str, str | KeyRow], answers: Iterable[tuple]) -> EvalResult:
    key = _normalise_key(answer_key)
    reasons, amounts = _collect(answers)
    flagged = {sid for sid, rs in reasons.items() if rs - {NO_ERROR}}
    errors = {sid for sid, (label, _) in key.items() if label != NO_ERROR}
    traps = set(key) - errors

    caught = sorted(errors & flagged)
    wrong_reason = [
        (sid, key[sid][0], "|".join(sorted(reasons[sid] - {NO_ERROR})))
        for sid in caught
        if reasons[sid] - {NO_ERROR} != {key[sid][0]}
    ]
    wrong_ids = {w[0] for w in wrong_reason}
    wrong_amount = [
        (sid, key[sid][1], amounts.get(sid))
        for sid in caught
        if sid not in wrong_ids and key[sid][1] is not None and amounts.get(sid) != key[sid][1]
    ]
    return EvalResult(
        planted=len(errors),
        flagged=len(flagged),
        caught=len(caught),
        missed=sorted(errors - flagged),
        false_alarms=sorted(flagged - errors),
        wrong_reason=wrong_reason,
        wrong_amount=wrong_amount,
        traps=len(traps),
        traps_quiet=len((traps & set(reasons)) - flagged),
        unanswered_traps=sorted(traps - set(reasons)),
    )


def passes(result: EvalResult, min_recall: float = 1.0, max_false_alarms: int = 0) -> bool:
    return result.recall >= min_recall and len(result.false_alarms) <= max_false_alarms


def release_problems(answer_key: Mapping[str, str | KeyRow], answers: Iterable[tuple]) -> list[str]:
    """The Step 7 bar: every row answered, recall 100%, 0 false alarms, 0 wrong reasons, 0 wrong amounts."""
    answers = list(answers)
    r = score(answer_key, answers)
    answered = {a[0] for a in answers}
    unanswered = sorted(set(answer_key) - answered)
    return (
        [f"not answered: {sid}" for sid in unanswered]
        + [f"missed: {sid}" for sid in r.missed if sid in answered]
        + [f"false alarm: {sid}" for sid in r.false_alarms]
        + [f"wrong reason: {sid} expected {exp}, got {got}" for sid, exp, got in r.wrong_reason]
        + [f"wrong amount: {sid} expected {exp}, got {got}" for sid, exp, got in r.wrong_amount]
    )


def _cents(value: str) -> int | None:
    text = value.strip().replace("$", "").replace(",", "")
    if not text:
        return None
    try:
        if "." in text:
            return int((Decimal(text) * 100).to_integral_value())
        return int(text)
    except InvalidOperation:
        return None


def load_csv_pairs(path: str | Path) -> list[tuple[str, str]]:
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if not {"statement_id", "reason"} <= set(reader.fieldnames or []):
            raise ValueError(f"{path}: needs columns statement_id and reason")
        return [(r["statement_id"].strip(), r["reason"].strip()) for r in reader]


def load_key(path: str | Path) -> dict[str, KeyRow]:
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        col = "label" if "label" in (reader.fieldnames or []) else "reason"
        return {
            r["statement_id"].strip(): (r[col].strip(), _cents(r.get("amount_owed_cents") or ""))
            for r in reader
        }


def load_trap_types(path: str | Path) -> dict[str, str]:
    with open(path, newline="") as f:
        return {
            r["statement_id"].strip(): r["trap_type"].strip()
            for r in csv.DictReader(f)
            if (r.get("trap_type") or "").strip()
        }


def trap_split(r: EvalResult, trap_types: Mapping[str, str]) -> dict[str, tuple[int, int]]:
    loud = set(r.false_alarms) | set(r.unanswered_traps)
    out: dict[str, tuple[int, int]] = {}
    for sid, kind in sorted(trap_types.items(), key=lambda x: x[1]):
        quiet, total = out.get(kind, (0, 0))
        out[kind] = (quiet + (sid not in loud), total + 1)
    return out


def load_answers(path: str | Path) -> list[tuple[str, str, int | None]]:
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if not {"statement_id", "reason"} <= set(reader.fieldnames or []):
            raise ValueError(f"{path}: needs columns statement_id and reason")
        return [
            (r["statement_id"].strip(), r["reason"].strip(), _cents(r.get("amount_owed_cents") or ""))
            for r in reader
        ]


def _ci(successes: int, n: int) -> str:
    lo, hi = wilson(successes, n)
    return f"{successes}/{n} (95% CI {lo:.0%}-{hi:.0%})"


def report(r: EvalResult, ok: bool, trap_types: Mapping[str, str] | None = None) -> str:
    lines = [
        f"{'PASS' if ok else 'FAIL'}  planted={r.planted} flagged={r.flagged} caught={r.caught}",
        f"recall={r.recall:.1%}  precision={r.precision:.1%}  reason accuracy={r.reason_accuracy:.1%}",
        f"right reasons: {_ci(r.right_reasons, r.planted)}",
    ]
    if r.traps:
        lines.append(f"traps stayed quiet: {_ci(r.traps_quiet, r.traps)}")
        if trap_types:
            split = trap_split(r, trap_types)
            lines.append("  by type: " + ", ".join(f"{k} {q}/{n}" for k, (q, n) in split.items()))
    if r.unanswered_traps:
        lines.append("traps not answered: " + ", ".join(r.unanswered_traps))
    if r.missed:
        lines.append("missed: " + ", ".join(r.missed))
    if r.false_alarms:
        lines.append("false alarms: " + ", ".join(r.false_alarms))
    lines += [f"wrong reason: {sid} expected {exp}, got {got}" for sid, exp, got in r.wrong_reason]
    lines += [f"wrong amount: {sid} expected {exp} cents, got {got}" for sid, exp, got in r.wrong_amount]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Score AI answers against an answer key.")
    p.add_argument("answer_key")
    p.add_argument("answers")
    args = p.parse_args(argv)
    result = score(load_key(args.answer_key), load_answers(args.answers))
    ok = passes(result)
    key, answers = load_key(args.answer_key), load_answers(args.answers)
    answered = {a[0] for a in answers} & set(key)
    traps = {sid for sid, (label, _) in key.items() if label == NO_ERROR}
    print(report(result, ok, load_trap_types(args.answer_key)))
    print(f"answered by the AI: {len(answered)}/{len(key)} rows (traps {len(answered & traps)}/{len(traps)})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
