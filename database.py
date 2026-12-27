"""PostgreSQL connections and explicit initialization of an empty database."""

import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


def connect(database_url=None):
    """Return a context-managed connection with named columns."""
    database_url = database_url or os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set DATABASE_URL to the financial app's PostgreSQL connection.")
    return psycopg.connect(database_url, row_factory=dict_row)


def initialize(database_url=None):
    """Create the app tables and default watchlists in one transaction."""
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with connect(database_url) as db:
        db.execute(schema)


if __name__ == "__main__":
    initialize()
