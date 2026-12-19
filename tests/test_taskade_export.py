"""Reading the AI's answers back from a Taskade export (CSV or API), exactly."""

import pytest

from payoutguard.taskade_export import Flag, read_flags, to_cents


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("228.57", 22857),
        ("'-395.15", -39515),  # Taskade formula guard: ' before cells starting with -
        ("-511.06", -51106),
        ("50", 5000),
        ("0.01", 1),
        ("0", 0),
        ("0.00", 0),
        ("$1,234.50", 123450),
        ("'+12.00", 1200),
    ],
)
def test_to_cents_is_exact(text, cents):
    assert to_cents(text) == cents


@pytest.mark.parametrize("text", ["", "abc", "1.234", "12.3.4", "'"])
def test_to_cents_rejects_bad_values(text):
    with pytest.raises(ValueError):
        to_cents(text)


def row(**kw):
    base = {"text": "ST-2026-11-0035", "ai_reason": "missing_merchant", "ai_owed_usd": "228.57",
            "ai_explanation": "One merchant was left out."}  # fmt: skip
    return {**base, **kw}


def test_reads_a_november_style_row_where_the_task_text_is_the_statement_id():
    flags, unanswered = read_flags([row()])
    assert flags == [Flag("ST-2026-11-0035", "missing_merchant", 22857, "One merchant was left out.")]
    assert unanswered == []


def test_eval_rows_use_the_statement_id_field_not_the_task_text():
    flags, _ = read_flags([row(text="E001", statement_id="ST-2026-03-0209", ai_reason="rounding",
                               ai_owed_usd="'-0.01")])  # fmt: skip
    assert flags[0].statement_id == "ST-2026-03-0209" and flags[0].cents == -1


def test_no_error_with_empty_amount_counts_as_zero():
    flags, _ = read_flags([row(ai_reason="no_error", ai_owed_usd="")])
    assert flags[0].reason == "no_error" and flags[0].cents == 0


def test_empty_reason_is_reported_as_unanswered_not_dropped_silently():
    flags, unanswered = read_flags([row(ai_reason=" ", ai_owed_usd="")])
    assert flags == [] and unanswered == ["ST-2026-11-0035"]


def test_blank_tasks_without_any_id_are_ignored():
    flags, unanswered = read_flags([{"text": "", "ai_reason": ""}])
    assert flags == [] and unanswered == []


def test_unknown_reason_is_an_error():
    with pytest.raises(ValueError, match="ST-2026-11-0035"):
        read_flags([row(ai_reason="fraud")])


def test_duplicate_statement_is_an_error():
    with pytest.raises(ValueError, match="duplicate"):
        read_flags([row(), row()])


def test_written_flags_load_back_into_the_scorer_exactly(tmp_path):
    from payoutguard.evals import load_answers
    from payoutguard.taskade_export import write_flags

    flags, _ = read_flags([row(), row(text="ST-2026-11-0140", ai_reason="overpaid", ai_owed_usd="'-511.06")])
    write_flags(flags, tmp_path / "flags.csv")
    assert load_answers(tmp_path / "flags.csv") == [
        ("ST-2026-11-0035", "missing_merchant", 22857),
        ("ST-2026-11-0140", "overpaid", -51106),
    ]


def test_project_title_row_without_any_fields_is_not_counted_as_unanswered():
    # listTasks returns the project's root title task with text only, no custom fields.
    flags, unanswered = read_flags([{"text": "PayoutGuard Eval (dev)"}, row()])
    assert len(flags) == 1 and unanswered == []
