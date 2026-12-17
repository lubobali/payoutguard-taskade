import pytest

from payoutguard.evals import load_csv_pairs, main, passes, score

KEY = {"A": "wrong_split", "B": "rounding", "C": "overpaid"}


def test_perfect_run():
    r = score(KEY, [("A", "wrong_split"), ("B", "rounding"), ("C", "overpaid")])
    assert (r.recall, r.precision, r.reason_accuracy) == (1.0, 1.0, 1.0)
    assert r.missed == [] and r.false_alarms == [] and r.wrong_reason == []
    assert passes(r)


def test_miss_is_reported_and_fails():
    r = score(KEY, [("A", "wrong_split"), ("B", "rounding")])
    assert r.missed == ["C"]
    assert r.recall == pytest.approx(2 / 3)
    assert not passes(r)


def test_false_alarm_is_reported_and_fails():
    r = score(KEY, [("A", "wrong_split"), ("B", "rounding"), ("C", "overpaid"), ("Z", "rounding")])
    assert r.false_alarms == ["Z"]
    assert r.precision == pytest.approx(3 / 4)
    assert not passes(r)


def test_wrong_reason_counts_as_caught_but_is_reported():
    r = score(KEY, [("A", "unlisted_fee"), ("B", "rounding"), ("C", "overpaid")])
    assert r.recall == 1.0
    assert r.wrong_reason == [("A", "wrong_split", "unlisted_fee")]
    assert r.reason_accuracy == pytest.approx(2 / 3)


def test_duplicate_flags_count_once():
    r = score(KEY, [("A", "wrong_split"), ("A", "wrong_split"), ("B", "rounding"), ("C", "overpaid")])
    assert r.flagged == 3 and r.precision == 1.0


def test_conflicting_reasons_on_same_row_are_wrong_reason():
    r = score(KEY, [("A", "wrong_split"), ("A", "rounding"), ("B", "rounding"), ("C", "overpaid")])
    assert r.wrong_reason == [("A", "wrong_split", "rounding|wrong_split")]


def test_unknown_reason_is_an_error():
    with pytest.raises(ValueError, match="unknown reason"):
        score(KEY, [("A", "bad_vibes")])


def test_unknown_reason_in_key_is_an_error():
    with pytest.raises(ValueError, match="unknown reason"):
        score({"A": "nope"}, [])


def test_empty_cases_do_not_divide_by_zero():
    r = score({}, [])
    assert (r.recall, r.precision) == (1.0, 1.0)
    assert passes(r)


def test_thresholds_can_be_relaxed_explicitly():
    r = score(KEY, [("A", "wrong_split"), ("B", "rounding")])
    assert passes(r, min_recall=0.6)


def test_load_csv_pairs(tmp_path):
    p = tmp_path / "flags.csv"
    p.write_text("statement_id,reason\nA, wrong_split \nB,rounding\n")
    assert load_csv_pairs(p) == [("A", "wrong_split"), ("B", "rounding")]


def test_load_csv_pairs_requires_columns(tmp_path):
    p = tmp_path / "flags.csv"
    p.write_text("id,why\nA,rounding\n")
    with pytest.raises(ValueError, match="statement_id"):
        load_csv_pairs(p)


def test_cli_exit_codes(tmp_path, capsys):
    key = tmp_path / "key.csv"
    good = tmp_path / "good.csv"
    bad = tmp_path / "bad.csv"
    key.write_text("statement_id,reason\nA,rounding\n")
    good.write_text("statement_id,reason\nA,rounding\n")
    bad.write_text("statement_id,reason\nB,rounding\n")
    assert main([str(key), str(good)]) == 0
    assert "PASS" in capsys.readouterr().out
    assert main([str(key), str(bad)]) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "missed: A" in out and "false alarms: B" in out
