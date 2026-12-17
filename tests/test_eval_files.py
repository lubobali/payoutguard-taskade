import json
from pathlib import Path

import pytest

from payoutguard.eval_files import FrozenKeyChanged, sha256, write_eval_files
from payoutguard.plant import PlantResult

DATA = Path(__file__).resolve().parents[1] / "data"


def tiny(label="wrong_split"):
    paid = [dict.fromkeys(("statement_id",), "ST-2026-05-0001")]
    keys = [
        {
            "set": "test",
            "statement_id": "ST-2026-05-0001",
            "label": label,
            "amount_owed_cents": 5,
            "trap_type": "",
        }
    ]
    return PlantResult(paid=paid, keys=keys)


def test_test_key_is_frozen(tmp_path):
    write_eval_files(tiny(), tmp_path, seed=1)
    write_eval_files(tiny(), tmp_path, seed=1)  # same content: fine
    with pytest.raises(FrozenKeyChanged):
        write_eval_files(tiny("rounding"), tmp_path, seed=1)
    m = write_eval_files(tiny("rounding"), tmp_path, seed=1, new_version=True)
    assert m["version"] == 2


@pytest.mark.skipif(not (DATA / "eval" / "MANIFEST.json").exists(), reason="needs make plant")
def test_committed_eval_files_match_manifest():
    m = json.loads((DATA / "eval" / "MANIFEST.json").read_text())
    for name, digest in m["files"].items():
        assert sha256(DATA / "eval" / name) == digest, f"{name} changed without a new manifest version"
    assert sha256(DATA / "statements_paid.csv") == m["statements_paid_sha256"]


@pytest.mark.skipif(not (DATA / "eval" / "MANIFEST.json").exists(), reason="needs make plant")
def test_planting_is_reproducible_from_committed_data():
    import csv

    from payoutguard.eval_files import KEY_COLUMNS, _csv_bytes
    from payoutguard.export import read_lines
    from payoutguard.plant import plant

    m = json.loads((DATA / "eval" / "MANIFEST.json").read_text())
    statements = list(csv.DictReader(open(DATA / "statements.csv", newline="")))
    roster = list(csv.DictReader(open(DATA / "agent_roster.csv", newline="")))
    r = plant(statements, read_lines(DATA), roster, seed=m["seed"])
    test_rows = [k for k in r.keys if k["set"] == "test"]
    assert _csv_bytes(KEY_COLUMNS, test_rows) == (DATA / "eval" / "test_key.csv").read_bytes()
