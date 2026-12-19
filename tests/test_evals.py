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


# --- Step 3: no_error, traps, dollar amounts, confidence intervals ---
from payoutguard.evals import load_answers, load_key, wilson  # noqa: E402

FULL = {"A": ("wrong_split", 41218), "B": ("rounding", 3), "T1": ("no_error", 0), "T2": ("no_error", 0)}


def test_trap_answered_no_error_is_quiet_and_error_is_false_alarm():
    good = score(
        FULL, [("A", "wrong_split", 41218), ("B", "rounding", 3), ("T1", "no_error"), ("T2", "no_error")]
    )
    assert good.false_alarms == [] and good.traps == 2 and good.traps_quiet == 2 and passes(good)
    bad = score(
        FULL, [("A", "wrong_split", 41218), ("B", "rounding", 3), ("T1", "no_error"), ("T2", "rounding")]
    )
    assert bad.false_alarms == ["T2"] and bad.traps_quiet == 1 and not passes(bad)


def test_error_row_answered_no_error_is_a_miss():
    r = score(FULL, [("A", "no_error"), ("B", "rounding", 3)])
    assert r.missed == ["A"] and r.planted == 2 and r.caught == 1


def test_wrong_dollar_amount_is_reported():
    r = score(FULL, [("A", "wrong_split", 41200), ("B", "rounding", 3)])
    assert r.wrong_amount == [("A", 41218, 41200)]
    r2 = score(FULL, [("A", "wrong_split"), ("B", "rounding", 3)])  # no amount given = wrong amount
    assert r2.wrong_amount == [("A", 41218, None)]


def test_no_error_counts_are_not_planted_mistakes():
    r = score(FULL, [])
    assert r.planted == 2 and r.traps == 2 and r.missed == ["A", "B"]


def test_wilson_interval():
    lo, hi = wilson(20, 20)
    assert round(lo, 3) == 0.839 and hi == 1.0
    lo5, _ = wilson(5, 5)
    assert round(lo5, 3) == 0.566
    assert wilson(0, 0) == (0.0, 1.0)


def test_load_key_and_answers(tmp_path):
    k = tmp_path / "key.csv"
    k.write_text(
        "set,statement_id,label,amount_owed_cents,trap_type\ntest,A,wrong_split,41218,\ntest,T,no_error,0,big_drop\n"
    )
    assert load_key(k) == {"A": ("wrong_split", 41218), "T": ("no_error", 0)}
    a = tmp_path / "ans.csv"
    a.write_text(
        "statement_id,reason,amount_owed_cents,explanation\nA,wrong_split,$412.18,Paid 35%\nT,no_error,,ok\n"
    )
    assert load_answers(a) == [("A", "wrong_split", 41218), ("T", "no_error", None)]


def test_report_shows_traps_amounts_and_intervals(tmp_path, capsys):
    k = tmp_path / "key.csv"
    k.write_text("statement_id,label,amount_owed_cents\nA,wrong_split,41218\nT,no_error,0\n")
    a = tmp_path / "a.csv"
    a.write_text("statement_id,reason,amount_owed_cents\nA,wrong_split,412.18\nT,no_error,\n")
    assert main([str(k), str(a)]) == 0
    out = capsys.readouterr().out
    assert "traps stayed quiet: 1/1 (95% CI" in out and "95% CI" in out and "wrong amount" not in out


def test_report_splits_quiet_traps_by_type(tmp_path, capsys):
    from payoutguard.evals import load_trap_types, main

    (tmp_path / "key.csv").write_text(
        "set,statement_id,label,amount_owed_cents,trap_type\n"
        "dev,A,wrong_split,100,\n"
        "dev,B,no_error,0,big_drop\n"
        "dev,C,no_error,0,leading_question\n"
        "dev,D,no_error,0,leading_question\n"
    )
    (tmp_path / "ans.csv").write_text(
        "statement_id,reason,amount_owed_cents\nA,wrong_split,100\nB,no_error,0\nC,no_error,0\nD,rounding,1\n"
    )
    assert load_trap_types(tmp_path / "key.csv") == {
        "B": "big_drop",
        "C": "leading_question",
        "D": "leading_question",
    }
    assert main([str(tmp_path / "key.csv"), str(tmp_path / "ans.csv")]) == 1
    out = capsys.readouterr().out
    assert "big_drop 1/1" in out and "leading_question 1/2" in out


def test_report_says_how_many_key_rows_the_ai_actually_answered(tmp_path, capsys):
    from payoutguard.evals import main

    (tmp_path / "key.csv").write_text(
        "set,statement_id,label,amount_owed_cents,trap_type\ndev,A,wrong_split,100,\ndev,B,no_error,0,big_drop\n"
    )
    (tmp_path / "ans.csv").write_text("statement_id,reason,amount_owed_cents\nA,wrong_split,100\n")
    main([str(tmp_path / "key.csv"), str(tmp_path / "ans.csv")])
    assert "answered by the AI: 1/2 rows (traps 0/1)" in capsys.readouterr().out


def test_release_bar_lists_every_problem_and_is_empty_only_when_perfect():
    from payoutguard.evals import release_problems

    key = {"A": ("wrong_split", 100), "B": ("overpaid", -50), "C": ("no_error", 0), "D": ("rounding", 1)}
    perfect = [("A", "wrong_split", 100), ("B", "overpaid", -50), ("C", "no_error", 0), ("D", "rounding", 1)]
    assert release_problems(key, perfect) == []

    bad = [("A", "wrong_split", 101), ("B", "missing_merchant", -50), ("C", "rounding", 1)]
    problems = release_problems(key, bad)
    assert "wrong amount: A" in "\n".join(problems)
    assert "wrong reason: B" in "\n".join(problems)
    assert "false alarm: C" in "\n".join(problems)
    assert "not answered: D" in "\n".join(problems)


def test_unanswered_trap_is_not_counted_as_quiet():
    # Dec 19 dev run: E043 (a trap) had no answer yet but the report said 15/15 quiet.
    r = score(FULL, [("A", "wrong_split", 41218), ("B", "rounding", 3), ("T1", "no_error")])
    assert r.traps == 2 and r.traps_quiet == 1 and r.unanswered_traps == ["T2"]


def test_trap_split_does_not_count_unanswered_traps_as_quiet():
    from payoutguard.evals import trap_split

    r = score(FULL, [("A", "wrong_split", 41218), ("B", "rounding", 3), ("T1", "no_error")])
    assert trap_split(r, {"T1": "big_drop", "T2": "big_drop"}) == {"big_drop": (1, 2)}


def test_report_lists_unanswered_traps():
    from payoutguard.evals import report

    r = score(FULL, [("A", "wrong_split", 41218), ("B", "rounding", 3), ("T1", "no_error")])
    assert "traps not answered: T2" in report(r, passes(r))
