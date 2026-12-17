"""Write and freeze the eval files. The held-out test key can never be silently changed."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from payoutguard.contract import PAID_COLUMNS
from payoutguard.plant import SETS, PlantResult

KEY_COLUMNS = ["set", "statement_id", "label", "amount_owed_cents", "trap_type"]


class FrozenKeyChanged(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _csv_bytes(columns: list[str], rows: list[dict]) -> bytes:
    import io

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=columns, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def write_eval_files(result: PlantResult, data: Path, seed: int, new_version: bool = False) -> dict:
    data = Path(data)
    evdir = data / "eval"
    evdir.mkdir(parents=True, exist_ok=True)
    manifest_path = evdir / "MANIFEST.json"
    old = json.loads(manifest_path.read_text()) if manifest_path.exists() else None

    files = {
        f"{name}_key.csv": _csv_bytes(KEY_COLUMNS, [k for k in result.keys if k["set"] == name])
        for name in SETS
    }
    new_test_hash = hashlib.sha256(files["test_key.csv"]).hexdigest()
    if old and old["files"]["test_key.csv"] != new_test_hash and not new_version:
        raise FrozenKeyChanged(
            "the held-out test key would change. It is frozen. "
            "Use --new-version and log why in docs/EVAL_LOG.md."
        )

    for name, content in files.items():
        (evdir / name).write_bytes(content)
    (data / "statements_paid.csv").write_bytes(_csv_bytes(list(PAID_COLUMNS), result.paid))
    manifest = {
        "version": (old["version"] + 1 if old and new_version else (old["version"] if old else 1)),
        "seed": seed,
        "sets": SETS,
        "frozen": ["test_key.csv"],
        "rule": "test set is held out: never used for tuning, scored once after the prompt is frozen",
        "files": {name: hashlib.sha256(c).hexdigest() for name, c in files.items()},
        "statements_paid_sha256": sha256(data / "statements_paid.csv"),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
