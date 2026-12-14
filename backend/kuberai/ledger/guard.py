"""Validates model-written SQL before it reaches the database. Pure, no DB."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

ALLOWED_TABLES = {"records"}
# Functions sqlglot has no typed node for. Anything else unknown is rejected.
ALLOWED_UNKNOWN_FUNCTIONS = {"to_char", "date_part", "age", "make_date", "btrim"}
FORBIDDEN = (exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter,
             exp.Command, exp.Into, exp.Lock)


class UnsafeQuery(ValueError):
    pass


def validate_sql(sql: str) -> str:
    """Return the query to execute, regenerated from the parsed tree so that what
    was checked is what runs. Raises UnsafeQuery."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except SqlglotError as e:
        raise UnsafeQuery(f"could not parse SQL: {e}") from e
    if len(statements) != 1:
        raise UnsafeQuery("exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.SetOperation)):
        raise UnsafeQuery("only SELECT queries are allowed")
    if any(tree.find_all(*FORBIDDEN)):
        raise UnsafeQuery("only plain read queries are allowed")

    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if table.db or table.catalog or table.name.lower() not in ALLOWED_TABLES | ctes:
            raise UnsafeQuery(f"table not allowed: {table.sql(dialect='postgres')}")
    for func in tree.find_all(exp.Anonymous):
        if func.name.lower() not in ALLOWED_UNKNOWN_FUNCTIONS:
            raise UnsafeQuery(f"function not allowed: {func.name}")
    return tree.sql(dialect="postgres")
