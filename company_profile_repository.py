import json

from database import connect


class CompanyProfileRepository:
    """Cache company profiles, shareholder data, annual reports and research by stock code."""

    def __init__(self, database_url):
        self.database_url = database_url

    def get_info(self, code):
        """Read a saved profile or return None on a cache miss."""
        with connect(self.database_url) as db:
            row = db.execute("SELECT * FROM company_info WHERE code = %s", (code,)).fetchone()
            return dict(row) if row else None

    def save_info(self, info):
        """Update only fields that have a new value."""
        with connect(self.database_url) as db:
            db.execute("""
                INSERT INTO company_info (
                    code, main_business, product_names, business_scope,
                    registered_address, office_address, fetched_at, partial
                ) VALUES (
                    %(code)s, %(main_business)s, %(product_names)s, %(business_scope)s,
                    %(registered_address)s, %(office_address)s, %(fetched_at)s, %(partial)s
                )
                ON CONFLICT(code) DO UPDATE SET
                    main_business = COALESCE(excluded.main_business, company_info.main_business),
                    product_names = COALESCE(excluded.product_names, company_info.product_names),
                    business_scope = COALESCE(excluded.business_scope, company_info.business_scope),
                    registered_address = COALESCE(excluded.registered_address, company_info.registered_address),
                    office_address = COALESCE(excluded.office_address, company_info.office_address),
                    fetched_at = excluded.fetched_at,
                    partial = excluded.partial
            """, info)

    def get_shareholders(self, code):
        """Load the latest saved shareholder report for this stock."""
        with connect(self.database_url) as db:
            row = db.execute("""
                SELECT report_period, records, fetched_at FROM shareholders
                WHERE code = %s ORDER BY report_period DESC LIMIT 1
            """, (code,)).fetchone()
        if row is None:
            return None

        report = dict(row)
        report["records"] = json.loads(report["records"])
        return report

    def save_shareholders(self, code, report_period, records, fetched_at):
        """Save the ordered list as one snapshot per stock and reporting period."""
        with connect(self.database_url) as db:
            db.execute("""
                INSERT INTO shareholders (code, report_period, records, fetched_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT(code, report_period) DO UPDATE SET
                    records = excluded.records, fetched_at = excluded.fetched_at
            """, (code, report_period, json.dumps(records, ensure_ascii=False), fetched_at))

    def get_annual_reports(self, code):
        """Read the cached list of annual report announcements for a stock."""
        with connect(self.database_url) as db:
            row = db.execute(
                "SELECT records, fetched_at FROM annual_reports WHERE code = %s", (code,)
            ).fetchone()
        if row is None:
            return None
        return {"records": json.loads(row["records"]), "fetched_at": row["fetched_at"]}

    def save_annual_reports(self, code, reports, fetched_at):
        """Replace the stock's previous list with one successful CNInfo response."""
        with connect(self.database_url) as db:
            db.execute("""
                INSERT INTO annual_reports (code, records, fetched_at) VALUES (%s, %s, %s)
                ON CONFLICT(code) DO UPDATE SET
                    records = excluded.records, fetched_at = excluded.fetched_at
            """, (code, json.dumps(reports, ensure_ascii=False), fetched_at))

    def get_research_reports(self, code):
        """Read saved reports newest first, including the most recent fetch time."""
        with connect(self.database_url) as db:
            rows = db.execute("""
                SELECT title, institution, report_date AS date, pdf_url AS url, fetched_at
                FROM research_reports WHERE code = %s
                ORDER BY report_date DESC, title, institution
            """, (code,)).fetchall()
        if not rows:
            return None
        return {
            "records": rows,
            "fetched_at": max(row["fetched_at"] for row in rows),
        }

    def save_research_reports(self, code, reports, fetched_at):
        """Merge filings and fill missing PDF links without losing saved links."""
        with connect(self.database_url) as db:
            for report in reports:
                db.execute("""
                    INSERT INTO research_reports
                        (code, title, institution, report_date, pdf_url, fetched_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT(code, title, institution, report_date) DO UPDATE SET
                        pdf_url = CASE WHEN research_reports.pdf_url = ''
                                      THEN excluded.pdf_url ELSE research_reports.pdf_url END,
                        fetched_at = excluded.fetched_at
                """, (code, report["title"], report["institution"], report["date"],
                      report["url"], fetched_at))
