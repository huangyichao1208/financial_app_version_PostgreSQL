"""Import a consistent SQLite snapshot into an initialized PostgreSQL database."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import psycopg
from psycopg import sql

from database import connect


# Keys and columns are explicit so the import does not depend on column order.
TABLES = {
    "watchlists": (
        ("category",), ("category", "name", "name_key"),
    ),
    "categorized_stocks": (
        ("category", "code"), ("category", "code", "name"),
    ),
    "notes": (
        ("id",), ("id", "code", "title", "content", "created_at"),
    ),
    "company_info": (
        ("code",), ("code", "main_business", "product_names", "business_scope",
                    "registered_address", "office_address", "fetched_at", "partial"),
    ),
    "shareholders": (
        ("code", "report_period"), ("code", "report_period", "records", "fetched_at"),
    ),
    "annual_reports": (
        ("code",), ("code", "records", "fetched_at"),
    ),
    "research_reports": (
        ("code", "title", "institution", "report_date"),
        ("code", "title", "institution", "report_date", "pdf_url", "fetched_at"),
    ),
    "market_amount": (
        ("date",), ("date", "sh_amount", "sz_amount", "total_amount"),
    ),
    "market_break_rate": (
        ("date",), ("date", "zt_count", "zb_count", "break_rate"),
    ),
}


def index_rows(rows, keys):
    return {tuple(row[key] for key in keys): row for row in rows}


def read_snapshot(source_path):
    """Snapshot a read-only source, including committed changes in its WAL."""
    with closing(sqlite3.connect(source_path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(":memory:")) as snapshot:
            source.backup(snapshot)
            snapshot.row_factory = sqlite3.Row
            present = {
                row["name"] for row in snapshot.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if not present.intersection(TABLES):
                raise ValueError("The SQLite file has no recognized financial app tables.")

            rows_by_table = {}
            for table, (keys, columns) in TABLES.items():
                rows = []
                if table in present:
                    query = f"SELECT {', '.join(columns)} FROM {table}"
                    if table == "watchlists":
                        query += " ORDER BY rowid"
                    rows = [dict(row) for row in snapshot.execute(query)]
                    if table == "company_info":
                        for row in rows:
                            if row["partial"] not in (0, 1):
                                raise ValueError("SQLite company_info contains an invalid partial flag.")
                            row["partial"] = bool(row["partial"])
                rows_by_table[table] = index_rows(rows, keys)

            note_sequence = 0
            if "sqlite_sequence" in present:
                row = snapshot.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name = 'notes'"
                ).fetchone()
                if row is not None:
                    note_sequence = row["seq"]
    return rows_by_table, note_sequence


def read_table(db, table, keys, columns):
    query = sql.SQL("SELECT {} FROM {}").format(
        sql.SQL(", ").join(map(sql.Identifier, columns)), sql.Identifier(table)
    )
    return index_rows(db.execute(query).fetchall(), keys)


def insert_rows(db, table, columns, rows):
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(sql.Placeholder() for _ in columns),
    )
    with db.cursor() as cursor:
        cursor.executemany(query, [tuple(row[column] for column in columns) for row in rows])


def migrate(source_path, database_url=None, *, apply=False):
    """Plan or atomically apply a merge that preserves PostgreSQL-only records."""
    source, sqlite_note_sequence = read_snapshot(source_path)
    summary = {}
    with connect(database_url) as db:
        # Keep the comparison and writes consistent if Flask or the collector is active.
        db.execute(sql.SQL("LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE").format(
            sql.SQL(", ").join(map(sql.Identifier, TABLES))
        ))

        expected = {}
        pending = {}
        for table, (keys, columns) in TABLES.items():
            target = read_table(db, table, keys, columns)
            incoming = source[table]
            comparison_columns = set(columns) - {"fetched_at"}
            conflicts = sum(
                key in target and any(target[key][column] != row[column] for column in comparison_columns)
                for key, row in incoming.items()
            )
            if conflicts:
                raise ValueError(f"{table}: {conflicts} conflicting row(s); import cancelled.")
            pending[table] = [row for key, row in incoming.items() if key not in target]
            expected[table] = incoming | target
            summary[table] = (len(incoming), len(pending[table]), len(expected[table]))

        watchlists = expected["watchlists"]
        if len({row["name_key"] for row in watchlists.values()}) != len(watchlists):
            raise ValueError("Watchlist names conflict across SQLite and PostgreSQL.")
        if any((category,) not in watchlists for category, _ in expected["categorized_stocks"]):
            raise ValueError("A stock belongs to a watchlist missing from both databases.")

        if apply:
            for table, (keys, columns) in TABLES.items():
                insert_rows(db, table, columns, pending[table])
                if read_table(db, table, keys, columns) != expected[table]:
                    raise ValueError(f"{table}: verification failed; import cancelled.")

            # Preserve SQLite's high-water mark even if its newest notes were deleted.
            last_used = db.execute("""
                SELECT pg_sequence_last_value(pg_get_serial_sequence('notes', 'id')::regclass)
                       AS last_used
            """).fetchone()["last_used"] or 0
            max_id = max((note_id for (note_id,) in expected["notes"]), default=0)
            high_water = max(sqlite_note_sequence, max_id)
            if high_water > last_used:
                db.execute(sql.SQL("ALTER TABLE notes ALTER COLUMN id RESTART WITH {}").format(
                    sql.Literal(high_water + 1)
                ))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to the original SQLite database")
    parser.add_argument("--apply", action="store_true", help="Write and verify the merge")
    args = parser.parse_args()
    try:
        summary = migrate(args.source, apply=args.apply)
    except (sqlite3.Error, psycopg.Error, RuntimeError, ValueError) as error:
        parser.exit(1, f"Import failed: {error}\n")

    print(f"{'Table':<20} {'SQLite':>7} {'New':>7} {'Total':>7}")
    for table, (source, new, total) in summary.items():
        print(f"{table:<20} {source:>7} {new:>7} {total:>7}")
    print("Import committed and verified." if args.apply else "Preview only. No rows written.")


if __name__ == "__main__":
    main()
