"""Schema migrations (Alembic), run on startup."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, inspect

BASELINE = "0001"  # the schema as it was when create_all() still built it


def config(connection: Connection) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    cfg.attributes["connection"] = connection
    return cfg


def upgrade(connection: Connection) -> None:
    cfg = config(connection)
    tables = set(inspect(connection).get_table_names())
    if "records" in tables and "alembic_version" not in tables:
        command.stamp(cfg, BASELINE)  # existing database: its tables are already there
    command.upgrade(cfg, "head")
