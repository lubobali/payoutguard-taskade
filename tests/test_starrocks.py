import pytest

from payoutguard.config import Settings
from payoutguard.starrocks import UnsafeSQL, check_select_only, run_select


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "  select a, b from pp_secure.sv_fin_earnings where month_start >= '2025-12-01'  ",
        "WITH t AS (SELECT 1 AS x) SELECT x FROM t;",
        "SELECT created_at, updated_by FROM t",  # column names that contain keywords are fine
    ],
)
def test_select_allowed(sql):
    check_select_only(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO t VALUES (1)",
        "DELETE FROM t",
        "GRANT SELECT ON t TO ROLE x",
        "SELECT 1; DROP TABLE t",
        "SELECT 1 /* hide */",
        "SELECT 1 -- hide",
        "SELECT * FROM t INTO OUTFILE 's3://x'",
        "SET PASSWORD = 'x'",
        "",
    ],
)
def test_everything_else_rejected(sql):
    with pytest.raises(UnsafeSQL):
        check_select_only(sql)


def test_guard_runs_before_connecting():
    def connect(**_):
        raise AssertionError("must not connect for unsafe SQL")

    with pytest.raises(UnsafeSQL):
        run_select("DROP TABLE t", Settings.from_env({}), connect=connect)


def test_run_select_uses_settings_and_returns_dicts():
    seen = {}

    class Cur:
        description = [("a",), ("b",)]

        def execute(self, sql):
            seen["sql"] = sql

        def fetchall(self):
            return [(1, 2)]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Conn:
        def cursor(self):
            return Cur()

        def close(self):
            seen["closed"] = True

    def connect(**kw):
        seen.update(kw)
        return Conn()

    s = Settings.from_env({"STARROCKS_USER": "finance_demo", "STARROCKS_PASSWORD": "pw-123"})
    rows = run_select("SELECT a, b FROM t", s, connect=connect)
    assert rows == [{"a": 1, "b": 2}]
    assert seen["user"] == "finance_demo" and seen["password"] == "pw-123" and seen["port"] == 9030
    assert seen["closed"]
