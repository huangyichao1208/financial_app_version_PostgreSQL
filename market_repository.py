from database import connect


class MarketRepository:
    """Store daily sentiment indicators in the same PostgreSQL database as the web app."""

    def __init__(self, database_url):
        self.database_url = database_url

    def list_amounts(self):
        """Return daily turnover in yuan, newest first."""
        with connect(self.database_url) as db:
            return db.execute("SELECT * FROM market_amount ORDER BY date DESC").fetchall()

    def list_break_rates(self):
        """Return daily limit-up and failed limit-up counts, newest first."""
        with connect(self.database_url) as db:
            return db.execute("SELECT * FROM market_break_rate ORDER BY date DESC").fetchall()

    def save_amount(self, day, sh, sz):
        """Insert or correct a complete pair of exchange totals."""
        with connect(self.database_url) as db:
            db.execute("""
                INSERT INTO market_amount VALUES (%s, %s, %s, %s)
                ON CONFLICT(date) DO UPDATE SET
                    sh_amount = excluded.sh_amount, sz_amount = excluded.sz_amount,
                    total_amount = excluded.total_amount
            """, (day.isoformat(), sh, sz, sh + sz))

    def save_break_rate(self, day, limit_up, broken, rate):
        """Save one validated pool result per trading date."""
        with connect(self.database_url) as db:
            db.execute("""
                INSERT INTO market_break_rate VALUES (%s, %s, %s, %s)
                ON CONFLICT(date) DO UPDATE SET
                    zt_count = excluded.zt_count, zb_count = excluded.zb_count,
                    break_rate = excluded.break_rate
            """, (day.isoformat(), limit_up, broken, rate))
