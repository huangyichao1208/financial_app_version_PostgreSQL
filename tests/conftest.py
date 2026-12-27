import os
from uuid import uuid4

import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from database import connect, initialize


@pytest.fixture
def database_factory():
    """Give each test its own empty schema in a dedicated test database."""
    test_url = os.environ.get("TEST_DATABASE_URL")
    if not test_url:
        pytest.fail("Set TEST_DATABASE_URL to a dedicated PostgreSQL test database.")

    schemas = []

    def create_database():
        name = f"test_{uuid4().hex}"
        with connect(test_url) as db:
            db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        schemas.append(name)
        url = make_conninfo(test_url, options=f"-c search_path={name}")
        initialize(url)
        return url

    yield create_database

    with connect(test_url) as db:
        for name in schemas:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))


@pytest.fixture
def database_url(database_factory):
    return database_factory()
