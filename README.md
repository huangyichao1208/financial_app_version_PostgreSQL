# Financial Research App

A personal financial research application for tracking Chinese A-share stocks, analyzing company fundamentals, and monitoring market sentiment.

Built using:

- Backend: Python, Flask
- Frontend: HTML, CSS, JavaScript, Jinja2
- Database: PostgreSQL
- Financial Data: AKShare
- Package Manager: uv
- Testing: pytest
- Task Scheduling: systemd timer

## Screenshots

| Watchlists | Net Profit Gap Stocks |
|:---:|:---:|
| ![Watchlists](docs/images/watchlists.png) | ![Gap Stocks](docs/images/gap-stocks.png) |
| **Company Information** | **Market Sentiment** |
| ![Company Info](docs/images/company-info.png) | ![Market Sentiment](docs/images/market-sentiment.png) |

## Features

- **Watchlists** — Create and manage personalized stock categories.
- **Net Profit Gap Stocks** — Filter quarterly records by YG (default), KB, BG or All and compare gap gains. Records without a source appear under YG.
- **Company Research** — View company profiles, shareholders, annual reports and research reports.
- **Market Links** — Access Tonghuashun, Xueqiu and TradingView.
- **Notes** — Create, edit and delete personal research notes.
- **Market Sentiment** — Track daily market turnover and limit-up break rates.

## Gap Stock Data

The Net Profit Gap Stocks page reads quarterly JSON files from [`data/gapstocks/`](data/gapstocks/).
See [gap_stock_json_extract](https://github.com/huangyichao1208/gap_stock_json_extract) for the code that collects the data and generates these files.

## sqlite version
See [financial_app_version1](https://github.com/huangyichao1208/financial_app_version1) for the code that use the database version of sqlite.

## Getting Started

Start a local PostgreSQL server and create an empty app database and a separate
test database. For an existing local PostgreSQL installation with command-line
tools configured for your development role, create them once with:

```sh
createdb financial_app
createdb financial_app_test
```

From the project directory:

```sh
uv sync --locked
export DATABASE_URL='postgresql://localhost/financial_app'
uv run database.py
uv run financial_app_server.py
```

Adjust the connection string for your role, port and authentication setup.
`uv run database.py` initializes the empty app database once, including the
four default watchlists. Run only the last command on subsequent launches while
PostgreSQL is running and `DATABASE_URL` is set.

Open [http://localhost:5000](http://localhost:5000) in your browser.

Run the tests against the separate database:

```sh
TEST_DATABASE_URL='postgresql://localhost/financial_app_test' uv run python -m pytest
```

Database tests create and remove their own schemas. The test role needs
permission to create schemas in the test database.

### Import existing SQLite data

With PostgreSQL running and the target already initialized, set
`DATABASE_URL` to the target database. Preview the import, then apply it once
the counts and target are confirmed.

```sh
uv run migrate_sqlite.py watchlists.sqlite3
uv run migrate_sqlite.py watchlists.sqlite3 --apply
```

The importer takes a consistent read-only snapshot of the SQLite file. It
reports the SQLite count, new rows and resulting total for each table. It
keeps existing PostgreSQL-only records and skips identical rows. When cached
content matches, it also keeps the existing PostgreSQL fetch timestamp. A row with
the same key and different values, or a conflicting watchlist name, stops
the import. The write and row verification complete in one transaction.

### `uv run collect_sentiment.py`

Collects missing market sentiment data from the last 14 calendar days.

Automatic daily collection is available on Linux using systemd timers.

See the [deployment guide](deploy/README.md) for more information.

## Documentation

- [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Development Progress](docs/PROGRESS.md)