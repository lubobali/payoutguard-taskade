"""Read-only access to the StarRocks back office.

Two layers of safety: the login is the existing audited finance user (SELECT on 3 secure views only),
and this module refuses anything that is not a single SELECT before it even connects.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from payoutguard.config import Settings

_WRITE_WORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|grant|revoke|create|truncate|replace|set|call|load|export|"
    r"submit|kill|outfile|use|install|uninstall|refresh|cancel)\b",
    re.I,
)


class UnsafeSQL(ValueError):
    pass


def check_select_only(sql: str) -> None:
    text = sql.strip().rstrip(";").strip()
    if not text:
        raise UnsafeSQL("empty SQL")
    if ";" in text:
        raise UnsafeSQL("only one statement allowed")
    if "--" in text or "/*" in text or "#" in text:
        raise UnsafeSQL("comments are not allowed (they can hide a second statement)")
    if not re.match(r"^(select|with)\b", text, re.I):
        raise UnsafeSQL("only SELECT / WITH queries are allowed")
    if m := _WRITE_WORDS.search(text):
        raise UnsafeSQL(f"write keyword not allowed: {m.group(0)}")


def _pymysql_connect(**kw: Any) -> Any:
    import pymysql

    return pymysql.connect(**kw)


def run_select(sql: str, settings: Settings, connect: Callable[..., Any] = _pymysql_connect) -> list[dict]:
    check_select_only(sql)
    conn = connect(
        host=settings.starrocks_host,
        port=settings.starrocks_port,
        user=settings.starrocks_user,
        password=settings.starrocks_password,
        connect_timeout=10,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]
    finally:
        conn.close()
