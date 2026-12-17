"""Month-end export: StarRocks (finance secure view) -> residual statements + independent totals."""

from __future__ import annotations

import csv
import gzip
import io
import json
from collections.abc import Callable
from pathlib import Path

from payoutguard.config import Settings
from payoutguard.contract import COLUMNS, validate_statements
from payoutguard.starrocks import run_select
from payoutguard.statements import build_statements, totals

LINES_SQL = (
    "SELECT month_start, merchant_id, agent_id, txn_count, sales_cents, chargebacks_cents, net_cents, "
    "residual_cents, "
    "commission_cents FROM pp_secure.sv_fin_earnings ORDER BY month_start, agent_id, merchant_id"
)
TOTALS_SQL = (
    "SELECT COUNT(DISTINCT agent_id, month_start) AS statements, COUNT(DISTINCT agent_id) AS agents, "
    "COUNT(DISTINCT month_start) AS months, SUM(sales_cents) AS sales_cents, "
    "SUM(residual_cents) AS residual_cents, SUM(commission_cents) AS paid_commission_cents "
    "FROM pp_secure.sv_fin_earnings"
)
# One-time DBA export of agent contracts (the "HR system"). Not run by the monthly export.
ROSTER_SQL = (
    "SELECT agent_id, agent_name, agent_email, commission_split_bps AS split_bps "
    "FROM pennyperfect.dim_agent ORDER BY agent_id"
)
LINE_COLUMNS = list(LINES_SQL.split("SELECT ")[1].split(" FROM")[0].replace(" ", "").split(","))


class ExportMismatch(RuntimeError):
    pass


def _write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def _write_lines_gz(path: Path, rows: list[dict]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=LINE_COLUMNS, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    tmp = path.with_suffix(".tmp")
    with gzip.GzipFile(tmp, "wb", mtime=0) as f:  # mtime=0: same data -> same bytes
        f.write(buf.getvalue().encode())
    tmp.replace(path)


def read_lines(outdir: Path) -> list[dict]:
    with gzip.open(Path(outdir) / "statement_lines.csv.gz", "rt", newline="") as f:
        return list(csv.DictReader(f))


def export_all(settings: Settings, outdir: Path, run: Callable = run_select) -> dict[str, int]:
    outdir = Path(outdir)
    roster = list(csv.DictReader(open(outdir / "agent_roster.csv", newline="")))
    lines = run(LINES_SQL, settings)
    statements = build_statements(lines, roster)
    validate_statements([{k: str(v) for k, v in r.items()} for r in statements])

    ours = totals(statements)
    theirs = {k: int(v) for k, v in run(TOTALS_SQL, settings)[0].items()}
    diff = {k: (ours[k], theirs.get(k)) for k in ours if ours[k] != theirs.get(k)}
    if diff:
        raise ExportMismatch(f"Python totals != StarRocks totals: {diff}")

    _write_lines_gz(outdir / "statement_lines.csv.gz", [{k: str(v) for k, v in r.items()} for r in lines])
    _write_csv(outdir / "statements.csv", list(COLUMNS), statements)
    (outdir / "starrocks_totals.json").write_text(json.dumps(theirs, indent=2) + "\n")
    return theirs


def export_roster(settings: Settings, outdir: Path, run: Callable = run_select) -> int:
    rows = run(ROSTER_SQL, settings)
    _write_csv(
        Path(outdir) / "agent_roster.csv", ["agent_id", "agent_name", "agent_email", "split_bps"], rows
    )
    return len(rows)
