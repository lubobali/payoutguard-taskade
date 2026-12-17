"""Score the AI's flags against the answer key of planted mistakes.

Rules are fixed in PLAN.md (Step 1) so the goalposts cannot move:
recall must be 100%, false alarms must be 0, wrong reasons are reported.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from payoutguard.contract import REASONS


@dataclass(frozen=True)
class EvalResult:
    planted: int
    flagged: int
    caught: int
    missed: list[str] = field(default_factory=list)
    false_alarms: list[str] = field(default_factory=list)
    wrong_reason: list[tuple[str, str, str]] = field(default_factory=list)

    @property
    def recall(self) -> float:
        return self.caught / self.planted if self.planted else 1.0

    @property
    def precision(self) -> float:
        return self.caught / self.flagged if self.flagged else 1.0

    @property
    def reason_accuracy(self) -> float:
        return (self.caught - len(self.wrong_reason)) / self.caught if self.caught else 1.0


def _check_reasons(reasons: Iterable[str], where: str) -> None:
    unknown = sorted(set(reasons) - REASONS)
    if unknown:
        raise ValueError(f"unknown reason code(s) in {where}: {', '.join(unknown)}")


def score(answer_key: Mapping[str, str], flags: Iterable[tuple[str, str]]) -> EvalResult:
    _check_reasons(answer_key.values(), "answer key")
    by_row: dict[str, set[str]] = defaultdict(set)
    for sid, reason in flags:
        by_row[sid].add(reason)
    _check_reasons({r for rs in by_row.values() for r in rs}, "flags")

    caught = [sid for sid in answer_key if sid in by_row]
    wrong = [
        (sid, answer_key[sid], "|".join(sorted(by_row[sid])))
        for sid in sorted(caught)
        if by_row[sid] != {answer_key[sid]}
    ]
    return EvalResult(
        planted=len(answer_key),
        flagged=len(by_row),
        caught=len(caught),
        missed=sorted(set(answer_key) - set(by_row)),
        false_alarms=sorted(set(by_row) - set(answer_key)),
        wrong_reason=wrong,
    )


def passes(result: EvalResult, min_recall: float = 1.0, max_false_alarms: int = 0) -> bool:
    return result.recall >= min_recall and len(result.false_alarms) <= max_false_alarms


def load_csv_pairs(path: str | Path) -> list[tuple[str, str]]:
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if not {"statement_id", "reason"} <= set(reader.fieldnames or []):
            raise ValueError(f"{path}: needs columns statement_id and reason")
        return [(r["statement_id"].strip(), r["reason"].strip()) for r in reader]


def report(r: EvalResult, ok: bool) -> str:
    lines = [
        f"{'PASS' if ok else 'FAIL'}  planted={r.planted} flagged={r.flagged} caught={r.caught}",
        f"recall={r.recall:.1%}  precision={r.precision:.1%}  reason accuracy={r.reason_accuracy:.1%}",
    ]
    if r.missed:
        lines.append("missed: " + ", ".join(r.missed))
    if r.false_alarms:
        lines.append("false alarms: " + ", ".join(r.false_alarms))
    lines += [f"wrong reason: {sid} expected {exp}, got {got}" for sid, exp, got in r.wrong_reason]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Score AI flags against the answer key.")
    p.add_argument("answer_key")
    p.add_argument("flags")
    args = p.parse_args(argv)
    result = score(dict(load_csv_pairs(args.answer_key)), load_csv_pairs(args.flags))
    ok = passes(result)
    print(report(result, ok))
    return 0 if ok else 1
