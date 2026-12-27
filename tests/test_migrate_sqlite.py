import sqlite3
from contextlib import closing

import psycopg
import pytest

from database import connect
from migrate_sqlite import migrate
from note_repository import NoteRepository
from watchlist_repository import WatchlistRepository


@pytest.fixture
def sqlite_source(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE watchlists (category TEXT, name TEXT, name_key TEXT);
            INSERT INTO watchlists VALUES ('custom_z', '科技', '科技'), ('custom_a', '能源', '能源');
            CREATE TABLE categorized_stocks (category TEXT, code TEXT, name TEXT);
            INSERT INTO categorized_stocks VALUES ('custom_z', '000001', '示例公司');
            CREATE TABLE notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT, title TEXT,
                content TEXT, created_at TEXT
            );
            INSERT INTO notes VALUES (41, '000001', '研究', '第一行\n第二行', '2026-12-22T10:00:00');
            INSERT INTO notes VALUES (60, '000001', '已删除', '', '2026-12-22T10:00:00');
            DELETE FROM notes WHERE id = 60;
        """)
    return path


def test_merge_preview_and_preserve_ids(sqlite_source, database_url):
    watchlists = WatchlistRepository(database_url)
    notes = NoteRepository(database_url)
    watchlists.save_stock("resources", "000002", "PostgreSQL only")
    original = sqlite_source.read_bytes()

    assert migrate(sqlite_source, database_url)["notes"] == (1, 1, 1)
    assert not notes.list_notes("000001")
    assert migrate(sqlite_source, database_url, apply=True)["notes"] == (1, 1, 1)
    assert list(watchlists.list_categories())[-2:] == ["custom_z", "custom_a"]
    assert watchlists.get_stock("custom_z", "000001")["name"] == "示例公司"
    assert watchlists.get_stock("resources", "000002")["name"] == "PostgreSQL only"
    assert notes.get_note("000001", 41)["content"] == "第一行\n第二行"
    assert notes.add_note("000001", "新笔记", "内容") == 61
    assert migrate(sqlite_source, database_url, apply=True)["notes"] == (1, 0, 2)
    assert sqlite_source.read_bytes() == original


def test_conflicting_notes_leave_both_databases_intact(sqlite_source, database_url):
    migrate(sqlite_source, database_url, apply=True)
    notes = NoteRepository(database_url)
    notes.update_note("000001", 41, "PostgreSQL edit", "keep")
    with pytest.raises(ValueError, match="notes: 1 conflicting"):
        migrate(sqlite_source, database_url, apply=True)
    assert notes.get_note("000001", 41)["title"] == "PostgreSQL edit"


def test_failed_write_rolls_back_prior_tables(sqlite_source, database_url):
    with closing(sqlite3.connect(sqlite_source)) as db, db:
        db.executescript("""
            CREATE TABLE market_amount (
                date TEXT, sh_amount REAL, sz_amount REAL, total_amount REAL
            );
            INSERT INTO market_amount VALUES ('2026-12-22', 'invalid', 1, 1);
        """)
    with pytest.raises(psycopg.errors.InvalidTextRepresentation):
        migrate(sqlite_source, database_url, apply=True)
    assert "custom_z" not in WatchlistRepository(database_url).list_categories()
    assert not NoteRepository(database_url).list_notes("000001")


def test_matching_cache_content_preserves_postgresql_timestamp(sqlite_source, database_url):
    with closing(sqlite3.connect(sqlite_source)) as db, db:
        db.executescript("""
            CREATE TABLE annual_reports (code TEXT, records TEXT, fetched_at TEXT);
            INSERT INTO annual_reports VALUES ('000001', '[]', '2026-12-20T10:00:00');
        """)
    with connect(database_url) as db:
        db.execute("""
            INSERT INTO annual_reports VALUES ('000001', '[]', '2026-12-27T10:00:00')
        """)

    assert migrate(sqlite_source, database_url, apply=True)["annual_reports"] == (1, 0, 1)
    with connect(database_url) as db:
        row = db.execute("SELECT fetched_at FROM annual_reports").fetchone()
    assert row["fetched_at"] == "2026-12-27T10:00:00"
