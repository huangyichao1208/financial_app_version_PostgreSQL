from uuid import uuid4

from psycopg.errors import ForeignKeyViolation

from database import connect


class WatchlistRepository:
    """
    Store watchlist categories and stock memberships.
    """

    def __init__(self, database_url):
        self.database_url = database_url

    def list_categories(self):
        """Return all remaining watchlists in creation order."""
        with connect(self.database_url) as db:
            rows = db.execute("SELECT category, name FROM watchlists ORDER BY position")
            return {row["category"]: row["name"] for row in rows}

    def add_category(self, name):
        """Give each new watchlist a unique URL even when reusing a deleted name."""
        name = name.strip()
        if not name:
            raise ValueError("Enter a watchlist name.")

        category = f"custom_{uuid4().hex}"
        with connect(self.database_url) as db:
            cursor = db.execute("""
                INSERT INTO watchlists (category, name, name_key) VALUES (%s, %s, %s)
                ON CONFLICT(name_key) DO NOTHING
            """, (category, name, name.casefold()))
            if not cursor.rowcount:
                raise ValueError("A watchlist with this name already exists.")
        return category

    def delete_category(self, category):
        """Delete one list and its memberships together, keeping shared profiles."""
        with connect(self.database_url) as db:
            cursor = db.execute("DELETE FROM watchlists WHERE category = %s", (category,))
            return cursor.rowcount == 1

    def list_stocks(self, category):
        """Return the selected list's stocks sorted by code."""
        with connect(self.database_url) as db:
            return db.execute(
                "SELECT code, name FROM categorized_stocks WHERE category = %s ORDER BY code",
                (category,),
            ).fetchall()

    def get_stock(self, category, code):
        """Find one saved company in the selected watchlist."""
        with connect(self.database_url) as db:
            return db.execute(
                "SELECT code, name FROM categorized_stocks WHERE category = %s AND code = %s",
                (category, code),
            ).fetchone()

    def save_stock(self, category, code, name):
        """Add a stock to the selected watchlist or update its name if already listed."""
        try:
            with connect(self.database_url) as db:
                db.execute("""
                    INSERT INTO categorized_stocks (category, code, name) VALUES (%s, %s, %s)
                    ON CONFLICT(category, code) DO UPDATE SET name = excluded.name
                """, (category, code, name))
        except ForeignKeyViolation as error:
            raise ValueError("Invalid watchlist.") from error

    def remove_stock(self, category, code):
        """Remove the stock from the selected watchlist only."""
        with connect(self.database_url) as db:
            db.execute(
                "DELETE FROM categorized_stocks WHERE category = %s AND code = %s",
                (category, code),
            )
