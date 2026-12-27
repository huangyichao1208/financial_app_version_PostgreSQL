from datetime import date, timedelta
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, url_for

from akshare_client import AKShareClient
from company_profile_repository import CompanyProfileRepository
from company_service import CompanyService
from gap_stock_repository import GapStockRepository
from market_repository import MarketRepository
from market_sentiment_service import MarketSentimentService
from note_repository import NoteRepository
from stock_finder import StockFinder
from watchlist_repository import WatchlistRepository


class FinancialAppServer:
    """Connect the Flask routes to the financial app's services and repositories."""

    def __init__(self, client=None):
        """Create one Flask app and share its AKShare client across features."""
        self.app = Flask(__name__)
        folder = Path(__file__).parent
        self.app.config["DATABASE"] = None
        self.app.config["STOCK_FILE"] = folder / "data/gapstocks/gapstock_20260630.json"
        self.client = AKShareClient() if client is None else client
        self.register_routes()

    def register_routes(self):
        """Use each bound method's name as the endpoint for url_for()."""
        # The homepage and category pages share the same view.
        self.app.add_url_rule("/watchlists/<category>", view_func=self.index, methods=["GET"])
        self.app.add_url_rule("/", view_func=self.index, methods=["GET"])
        self.app.add_url_rule("/gap-stocks", view_func=self.gap_stocks, methods=["GET"])

        self.app.add_url_rule("/sentiment", view_func=self.sentiment, methods=["GET"])
        self.app.add_url_rule(
            "/sentiment/<indicator>", view_func=self.sentiment, methods=["GET"]
        )
        self.app.add_url_rule(
            "/sentiment/<indicator>/refresh", view_func=self.refresh_sentiment, methods=["POST"]
        )

        self.app.add_url_rule(
            "/watchlists/<category>/new", view_func=self.create_watchlist, methods=["POST"]
        )
        self.app.add_url_rule("/watchlists/new", view_func=self.create_watchlist, methods=["POST"])
        self.app.add_url_rule(
            "/watchlists/<category>/delete", view_func=self.delete_watchlist, methods=["POST"]
        )
        self.app.add_url_rule("/watchlists/add", view_func=self.add_to_watchlist, methods=["POST"])
        self.app.add_url_rule(
            "/watchlists/<category>/<code>/remove",
            view_func=self.remove_from_watchlist, methods=["POST"],
        )
        self.app.add_url_rule(
            "/watchlists/<category>/<code>/info", view_func=self.watchlist_info, methods=["GET"]
        )
        self.app.add_url_rule(
            "/watchlists/<category>/<code>/<section>/refresh",
            view_func=self.refresh_company_section, methods=["POST"],
        )

        self.app.add_url_rule(
            "/watchlists/<category>/<code>/notes/new",
            view_func=self.save_note, methods=["GET", "POST"],
        )
        self.app.add_url_rule(
            "/watchlists/<category>/<code>/notes/<int:note_id>/edit",
            view_func=self.save_note, methods=["GET", "POST"],
        )
        self.app.add_url_rule(
            "/watchlists/<category>/<code>/notes/<int:note_id>/delete",
            view_func=self.delete_note, methods=["POST"],
        )

    def get_market_service(self):
        """Use the same calculations and database as the standalone collector."""
        repository = MarketRepository(self.app.config["DATABASE"])
        return MarketSentimentService(self.client, repository)

    def sentiment(self, indicator=None):
        """Show the two indicators or one saved history, newest first."""
        service = self.get_market_service()
        if indicator is not None and indicator not in service.INDICATORS:
            abort(404)

        latest = service.target_date()
        while latest.weekday() >= 5:
            latest -= timedelta(days=1)
        return render_template(
            "sentiment.html",
            indicator=indicator,
            indicators=service.INDICATORS,
            rows=service.history(indicator) if indicator else [],
            latest=latest.isoformat(),
            selected_date=request.args.get("date", latest.isoformat()),
            status=request.args.get("status"),
        )

    def refresh_sentiment(self, indicator):
        """Refresh only the chosen indicator and date, then display saved history."""
        service = self.get_market_service()
        if indicator not in service.INDICATORS:
            abort(404)
        if request.form.get("action") == "fill":
            results = service.fill_gaps(indicator)
            status = "partial" if any(value in ("failed", "incomplete") for value in results.values()) else "checked"
            return redirect(url_for("sentiment", indicator=indicator, status=status))
        try:
            day = date.fromisoformat(request.form.get("date", ""))
        except ValueError:
            abort(400, "Invalid trading date.")
        if day > service.target_date():
            abort(400, "Choose a completed trading date.")
        status = service.refresh(indicator, day)
        return redirect(url_for("sentiment", indicator=indicator, date=day, status=status))

    def get_gap_stock_repository(self):
        """Use the configured quarterly file to locate the gap stock lists."""
        return GapStockRepository(self.app.config["STOCK_FILE"])

    def selected_period(self, repository):
        """Validate the quarterly list filters."""
        years = repository.get_available_years()
        year = request.args.get("year", repository.default_year)
        quarter = request.args.get("quarter", repository.default_quarter)
        if year not in years or quarter not in repository.QUARTERS:
            abort(400, "Invalid reporting period.")

        sort = request.args.get("sort", "desc")
        if sort not in ("asc", "desc"):
            abort(400, "Invalid sort order.")

        source = request.args.get("source", "yg")
        if source not in repository.SOURCES:
            abort(400, "Invalid stock source.")

        return year, quarter, sort, source, years

    def get_watchlist_repository(self):
        """Use the current database path, including temporary paths in tests."""
        return WatchlistRepository(self.app.config["DATABASE"])

    def get_note_repository(self):
        """Use the configured database for all company notes."""
        return NoteRepository(self.app.config["DATABASE"])

    def get_saved_stock(self, category, code):
        """Require a saved watchlist entry before reading or refreshing its profile."""
        repository = self.get_watchlist_repository()
        categories = repository.list_categories()
        if category not in categories:
            abort(404)
        stock = repository.get_stock(category, code)
        if stock is None:
            abort(404)
        return stock, categories[category]

    def get_company_service(self):
        """Connect the company service to AKShare and the local database."""
        repository = CompanyProfileRepository(self.app.config["DATABASE"])
        return CompanyService(self.client, repository)

    def index(self, category=None):
        """Open the requested list or the first remaining watchlist."""
        return self.render_watchlist(category)

    def render_watchlist(self, category, error=None):
        """Keep the current watchlist visible if a new category name is invalid."""
        repository = self.get_watchlist_repository()
        categories = repository.list_categories()
        if category is None:
            category = list(categories)[0] if categories else None
        elif category not in categories:
            abort(404)
        return render_template(
            "index.html",
            categories=categories,
            error=error,
            category=category,
            stocks=repository.list_stocks(category) if category else [],
            missing=request.args.get("missing"),
        )

    def gap_stocks(self):
        repository = self.get_gap_stock_repository()
        year, quarter, sort, source, years = self.selected_period(repository)
        stocks = repository.load_stocks(year, quarter, source)
        if stocks:
            # Python's stable sort keeps the newest date first when gains are equal.
            stocks.sort(key=lambda row: row["公告日期"], reverse=True)
            stocks.sort(key=lambda row: row["跳空涨幅"], reverse=(sort == "desc"))

        return render_template(
            "gap_stocks.html",
            period=f"{year} {repository.QUARTERS[quarter]}",
            years=years,
            quarters=repository.QUARTERS,
            selected_year=year,
            selected_quarter=quarter,
            sources=repository.SOURCES,
            selected_source=source,
            sort=sort,
            stocks=stocks,
            categories=self.get_watchlist_repository().list_categories(),
        )

    def create_watchlist(self, category=None):
        """Create a watchlist and open it immediately."""
        repository = self.get_watchlist_repository()
        if category is not None and category not in repository.list_categories():
            abort(404)
        try:
            new_category = repository.add_category(request.form.get("name", ""))
        except ValueError as error:
            return self.render_watchlist(category, str(error)), 400
        return redirect(url_for("index", category=new_category))

    def delete_watchlist(self, category):
        """Delete the selected list only after the user confirms."""
        if request.form.get("confirm") != "yes":
            abort(400, "Confirm watchlist deletion.")
        if not self.get_watchlist_repository().delete_category(category):
            abort(404)
        return redirect(url_for("index"))

    def add_to_watchlist(self):
        category = request.form.get("category")
        repository = self.get_watchlist_repository()
        if category not in repository.list_categories():
            abort(400, "Invalid watchlist.")

        query = request.form.get("stock_query", "").strip()
        finder = StockFinder(self.get_gap_stock_repository(), self.client)
        match = finder.find_stock(query)

        if not match:
            return redirect(url_for("index", category=category, missing=query))

        code, name = match
        try:
            repository.save_stock(category, code, name)
        except ValueError as error:
            abort(400, str(error))
        return redirect(url_for("index", category=category))

    def refresh_company_section(self, category, code, section):
        """Refresh the selected section and return to the same company and category."""
        self.get_saved_stock(category, code)
        if section not in CompanyService.REFRESHABLE_SECTIONS:
            abort(404)

        status = self.get_company_service().refresh_section(section, code)
        return redirect(url_for(
            "watchlist_info", category=category, code=code, section=section, refresh=status,
        ))

    def watchlist_info(self, category, code):
        """Show a saved company independently of the quarterly stock lists."""
        stock, category_name = self.get_saved_stock(category, code)
        section = request.args.get("section", "info")
        if section not in CompanyService.SECTIONS:
            abort(404)

        refresh = request.args.get("refresh")
        if section == "notes":
            content = self.get_note_repository().list_notes(code)
        else:
            # A failed POST must not trigger a second lookup on redirect.
            service = self.get_company_service()
            content = service.get_section(section, code, fetch_if_missing=refresh != "failed")
        return render_template(
            "watchlist_info.html",
            content=content,
            refresh=refresh,
            sections=CompanyService.SECTIONS,
            can_refresh=section in CompanyService.REFRESHABLE_SECTIONS,
            section=section,
            stock=stock,
            category=category,
            category_name=category_name,
        )

    def save_note(self, category, code, note_id=None):
        """Show the shared editor on GET and save a new or edited note on POST."""
        stock, _ = self.get_saved_stock(category, code)
        repository = self.get_note_repository()
        notes_url = url_for("watchlist_info", category=category, code=code, section="notes")
        note = None
        if note_id is not None:
            note = repository.get_note(code, note_id)
            if note is None:
                abort(404)

        error = None
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            content = request.form.get("content", "")
            if not title or not content.strip():
                error = "Enter both a title and content."
            else:
                if note_id is None:
                    repository.add_note(code, title, content)
                elif not repository.update_note(code, note_id, title, content):
                    abort(404)
                return redirect(notes_url)

        return render_template(
            "note_form.html", stock=stock, note=note, error=error, notes_url=notes_url,
        ), 400 if error else 200

    def delete_note(self, category, code, note_id):
        """Require confirmation before removing a shared company note."""
        self.get_saved_stock(category, code)
        if request.form.get("confirm") != "yes":
            abort(400, "Confirm note deletion.")
        if not self.get_note_repository().delete_note(code, note_id):
            abort(404)
        return redirect(url_for("watchlist_info", category=category, code=code, section="notes"))

    def remove_from_watchlist(self, category, code):
        repository = self.get_watchlist_repository()
        if category not in repository.list_categories():
            abort(404)
        repository.remove_stock(category, code)
        return redirect(url_for("index", category=category))


server = FinancialAppServer()
app = server.app


if __name__ == "__main__":
    app.run()
