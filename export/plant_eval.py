"""Plant mistakes + traps and write the frozen eval files. Usage: make plant [ARGS=--new-version]"""

import argparse
import csv
from pathlib import Path

from payoutguard.eval_files import write_eval_files
from payoutguard.export import read_lines
from payoutguard.plant import plant

SEED = 20261217

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--new-version", action="store_true", help="allow a new test key (must be logged)")
    args = ap.parse_args()
    data = Path(__file__).resolve().parents[1] / "data"
    statements = list(csv.DictReader(open(data / "statements.csv", newline="")))
    roster = list(csv.DictReader(open(data / "agent_roster.csv", newline="")))
    result = plant(statements, read_lines(data), roster, seed=SEED)
    m = write_eval_files(result, data, SEED, new_version=args.new_version)
    print(
        f"plant OK: {len(result.paid)} paid statements, {len(result.keys)} key rows, manifest v{m['version']}"
    )
