# FR-01 — Single-quarter list

Flask handles GET /gap-stocks in financial_app_server.py. Each request reads the configured local file, derives the reporting quarter from its filename and sorts the records in memory. Jinja renders a read-only HTML table. This keeps Roger's file as the sole data source and avoids a database or import step for one small list.

## FR-02 — Period selection

A GET form sends year and quarter as query parameters so the view can be bookmarked. Flask checks the year against discovered years and the quarter against the four quarter-end codes before constructing the filename. STOCK_FILE still sets the default period and data directory.

## FR-03 — Sort direction

The GET form submits sort with year and quarter. Flask validates asc or desc. Python sorts by newest announcement first, then by numeric gap gain. The second sort preserves the first sort's order for tied gains.

## FR-04 — Company details

FR-11 retired the quarterly detail route. The six-section watchlist page remains available.

## FR-05 — Watchlists

Flask routes handle GET for display and POST followed by a redirect for changes. StockFinder asks GapStockRepository to search quarterly files newest first.

SQLite creates watchlists.sqlite3 locally on first use. The categorized_stocks table uses (category, code) as its primary key and stores codes as text to preserve leading zeros. Parameterized queries keep data separate from SQL. Each operation closes its connection. Tests substitute a temporary database.

Routes in financial_app_server.py create a WatchlistRepository using the current DATABASE setting. The repository stores the path and owns SQLite connections, table creation and queries. It can run independently of Flask.

## FR-06 — Navigation

| URL | Flask view | Template | Purpose |
| --- | --- | --- | --- |
| `/` | `index()` | `index.html` | My Watchlists, first remaining list |
| `/watchlists/<category>` | `index(category)` | `index.html` | Selected watchlist |
| `/gap-stocks` | `gap_stocks()` | `gap_stocks.html` | Quarterly filters, sorting and stock list |
| `/watchlists/<category>/<code>/info` | `watchlist_info()` | `watchlist_info.html` | Saved company sections |

Watchlist changes redirect to the selected category. Company details link back to the selected watchlist.

## FR-07 — Watchlist lookup and company previews

A failed lookup redirects to the current category with the missing query. The template displays a single inline message. There is no manual entry.

GET /watchlists/<category>/<code>/info uses WatchlistRepository.get_stock() to read a saved company. The section query parameter selects the section in watchlist_info.html.

CompanyService in company_service.py provides one method per section. The route validates the section and passes it with the stock code to get_section(). Only the selected method runs.

### Stylesheets

Each template loads `static/css/base.css` first, then the stylesheet matching its filename. Shared typography, layout, forms, tables, navigation and responsive rules live in base.css.

| Stylesheet | Responsibility |
| --- | --- |
| index.css | Watchlist header and removal controls |
| gap_stocks.css | Gap gain column and watchlist picker |
| watchlist_info.css | Company Info cards and section previews |

## FR-08 — StockFinder and AKShareClient

The add route injects GapStockRepository and AKShareClient into StockFinder. The finder returns a (code, name) pair on success. After a local miss, StockFinder calls the client only for six-digit codes. The route handles the result and WatchlistRepository saves matches. CompanyService continues to handle detail sections only.

### Shared constants

FR-08 moved `QUARTERS`, `CATEGORIES` and `COMPANY_SECTIONS` into `constants.py`. FR-11 moved categories out of constants.py and into SQLite through WatchlistRepository. FR-12 removed `constants.py` and placed the remaining mappings on their owning classes. Database and stock file paths remain in `app.config`.

## FR-09 — Company Info

**Add stock** searches for a company. **Open Info** reads its saved profile. **Refresh** requests new data for the selected code.

| Flow | Python file | Function or method | Calls or uses | Responsibility |
| --- | --- | --- | --- | --- |
| Select period | `financial_app_server.py` | `get_gap_stock_repository()`, `selected_period(repository)` | `GapStockRepository` | Build the repository from `STOCK_FILE` and validate year, quarter and sort parameters. |
| List years | `gap_stock_repository.py` | `GapStockRepository.get_available_years()` | `_periods()`, `QUARTERS` | Discover quarter-end files and include the default year even if its file is missing. |
| Browse stocks | `gap_stock_repository.py` | `GapStockRepository.load_stocks()` | Quarterly JSON | Return a list for the selected quarter or `None` for a missing file. The Flask view sorts the list. |
| Quarterly details | `gap_stock_repository.py` | `GapStockRepository.get_stock()` | `load_stocks()` | Find the full record for the requested code in one quarter only. |
| Local lookup | `gap_stock_repository.py` | `GapStockRepository.find_stock()` | `_periods()`, `load_stocks()` | Search all quarters newest first for an exact code or name. Return the code and name or `None`. |
| Add stock | `financial_app_server.py` | `add_to_watchlist()` | `StockFinder`, `WatchlistRepository.save_stock()` | Inject `GapStockRepository` and `AKShareClient` into the finder. Save the matched code and name in the selected category. |
| Add stock | `stock_finder.py` | `StockFinder.find_stock()` | `GapStockRepository.find_stock()` → `AKShareClient.find_stock()` | Search JSON first. Only send unmatched six-digit codes to the client. |
| Add stock | `akshare_client.py` | `AKShareClient.find_stock()` | `get_profile()` → `get_business()` | Prefer the CNInfo name. THS echoes the input code, so require actual business data before accepting a fallback match. |
| Open or refresh | `financial_app_server.py` | `get_saved_stock()` | `WatchlistRepository.get_stock()` | Check membership in the requested category. Return HTTP 404 for an unknown category or missing stock. |
| Open or refresh | `financial_app_server.py` | `get_company_service()` | `CompanyService(client, repository)` | Inject an `AKShareClient` and a `CompanyProfileRepository` into the service. |
| Open Info | `financial_app_server.py` | `watchlist_info()` | `CompanyService.get_section()` | Validate the selected section and render `watchlist_info.html`. After a failed refresh, read only the cache to avoid a second request. |
| Open Info | `company_service.py` | `CompanyService.get_section()` | `get_company_info()` for Info | Run only the selected section's method. The other five sections still return preview text. |
| Open Info | `company_service.py` | `CompanyService.get_company_info()` | `CompanyProfileRepository.get_info()` | Read SQLite first. On a cache miss, fetch and save the profile, then read it back for display. |
| Refresh | `financial_app_server.py` | `refresh_company_info(category, code)` | `CompanyService.refresh_company_info(code)` | Handle the Refresh button's POST request, then redirect to Info with the update status. |
| First load or refresh | `company_service.py` | `CompanyService.refresh_company_info()` | `AKShareClient`, `CompanyProfileRepository.save_info()` | Request both sources independently. Save available fields, retrieval time and partial status. Skip the write if all fields are empty. |
| Fetch data | `akshare_client.py` | `AKShareClient.get_business()` | `ak.stock_zyjs_ths()` | Read 主营业务, 产品名称 and 经营范围 from THS. |
| Fetch data | `akshare_client.py` | `AKShareClient.get_profile()` | `ak.stock_profile_cninfo()` | Read the A-share code, company name, 注册地址 and 办公地址 from CNInfo. |
| Validate data | `akshare_client.py` | `AKShareClient._first_record()` | Pandas DataFrame | Replace missing values, read the first record and reject a mismatched stock code. |
| Store profiles | `company_profile_repository.py` | `CompanyProfileRepository._connect()`, `get_info()`, `save_info()` | `watchlists.sqlite3` → `company_info` | Share one profile per stock code across categories. SQL `COALESCE` preserves old values for missing fields. Removing a watchlist entry leaves the profile intact. |

## FR-10 — Shared section refresh

One POST route replaces the Info-only handler from FR-09 so new data sources can reuse the form and navigation.

| Flow | File | Function or method | Relationship | Responsibility |
|---|---|---|---|---|
| Submit | `templates/watchlist_info.html` | `url_for('refresh_company_section', ...)` | Shared form → Flask | POST to `/watchlists/<category>/<code>/<section>/refresh` for every section except Notes. |
| Validate | `financial_app_server.py` | `refresh_company_section()` | Flask → `CompanyService` | Check watchlist membership and reject Notes or unknown sections with 404. |
| Refresh | `company_service.py` | `CompanyService.refresh_section()` | Calls `refresh_company_info()` for Info | Return updated or failed for Info. Return unavailable for previews without calling AKShare or writing to SQLite. |
| Return | `financial_app_server.py` | `watchlist_info()` | Flask → template | Keep the category and code in the existing GET path and pass section and refresh status in the query string. |

## FR-11 — Watchlist management and direct selection

| Flow | File | Function or method | Relationship | Responsibility |
|---|---|---|---|---|
| Create | `financial_app_server.py` | `create_watchlist()` | POST from `index.html` → `WatchlistRepository.add_category()` | Redirect to the new list or use `render_watchlist()` to show a validation error on the original list. |
| Initialize | `watchlist_repository.py` | `_initialize_categories()` | `WatchlistRepository` → SQLite | Insert the four default categories only when creating the `watchlists` table. An existing empty table stays empty. |
| Store | `watchlist_repository.py` | `add_category()` | SQLite → `watchlists` | Store a trimmed name and unique case-folded key. New lists use UUIDs so an old URL cannot target a new list with the same name. |
| List | `watchlist_repository.py` | `list_categories()` | SQLite → Flask | Both pages and route validation use the same mapping in creation order. The homepage selects the first remaining list or shows the creation form. |
| Delete | `financial_app_server.py` | `delete_watchlist()` | POST → `WatchlistRepository.delete_category()` | Require confirmation. Delete the category and its memberships in one transaction. Shared company profiles and quarterly data are independent. |
| Choose | `templates/gap_stocks.html`, `static/gap_stocks.js` | Company button click | `gap_stocks()` → shared dialog | Reset the selection and copy the clicked code into the hidden stock_query field. Cancel closes the dialog locally. |
| Save | `financial_app_server.py` | `add_to_watchlist()` | `StockFinder` → `WatchlistRepository.save_stock()` | Reuse the homepage lookup and save flow, including newest-first local name resolution. |

## FR-12 — FinancialAppServer

| Flow | File | Method or object | Relationship | Responsibility |
|---|---|---|---|---|
| Start | `financial_app_server.py` | `FinancialAppServer.__init__()` | Server owns a Flask app | Set the two data paths and use the injected client or create one AKShareClient. |
| Register | `financial_app_server.py` | `register_routes()` | Flask → bound methods | Pass each method to `add_url_rule()`. Flask calls it when a request arrives. The method name remains the endpoint used by Jinja. |
| Read data | `financial_app_server.py` | `get_gap_stock_repository()`, `get_watchlist_repository()` | Server → repositories | Read the current Flask configuration on demand so tests can substitute temporary files after startup. |
| Find and display | `financial_app_server.py` | `add_to_watchlist()`, `get_company_service()` | StockFinder and CompanyService share `self.client` | Reuse the same data client. CompanyService receives a CompanyProfileRepository for the current database. |
| Launch | `financial_app_server.py` | `app = server.app` | Flask CLI and tests → Flask app | Import `app` with `from financial_app_server import app`. Run `uv run financial_app_server.py` to start Flask. |

### Class attributes

| File | Class attribute | Used by | Purpose |
|---|---|---|---|
| `company_service.py` | `CompanyService.SECTIONS` | Company views and refresh validation | Keep the six navigation labels and valid section keys together. |
| `gap_stock_repository.py` | `GapStockRepository.QUARTERS` | File discovery and quarterly views | Use the same dates for JSON file discovery, filter validation and labels. |

### Route comparison with FR-11

All paths, methods and endpoints are unchanged. Flask registers the static route automatically.

| Method and URL | FR-11 endpoint | FR-12 handler |
|---|---|---|
| `POST /watchlists/add` | `add_to_watchlist` | `self.add_to_watchlist` |
| `POST /watchlists/<category>/new` | `create_watchlist` | `self.create_watchlist` |
| `POST /watchlists/new` | `create_watchlist` | `self.create_watchlist` |
| `POST /watchlists/<category>/delete` | `delete_watchlist` | `self.delete_watchlist` |
| `GET /gap-stocks` | `gap_stocks` | `self.gap_stocks` |
| `GET /watchlists/<category>` | `index` | `self.index` |
| `GET /` | `index` | `self.index` |
| `POST /watchlists/<category>/<code>/<section>/refresh` | `refresh_company_section` | `self.refresh_company_section` |
| `POST /watchlists/<category>/<code>/remove` | `remove_from_watchlist` | `self.remove_from_watchlist` |
| `GET /static/<path:filename>` | `static` | `static` |
| `GET /watchlists/<category>/<code>/info` | `watchlist_info` | `self.watchlist_info` |

## FR-13 — Top shareholders

| Flow | File | Method | Relationship | Responsibility |
|---|---|---|---|---|
| Open | `financial_app_server.py` | `watchlist_info()` | Server → `CompanyService.get_section()` | Pass the selected section and suppress a second fetch after a failed POST. |
| Read | `company_service.py` | `get_shareholders()` | Service → `CompanyProfileRepository` | Load the latest report first. Fetch on a cache miss and prepare the report date and remarks for display. |
| Search | `company_service.py` | `refresh_shareholders()`, `period_candidates()` | Service → `AKShareClient` | Use quarter ends from `GapStockRepository.QUARTERS`, independent of local JSON availability. Stop on success or before going behind the cached period. |
| Request | `akshare_client.py` | `prefixed_code()`, `get_shareholders()` | Client → `ak.stock_gdfx_top_10_em()` | Prefix the stock code, request one period and convert the DataFrame to records. Preserve missing values as None and return an empty list on failure. |
| Store | `company_profile_repository.py` | `save_shareholders()`, `get_shareholders()` | Repository → SQLite `shareholders` | Save the ordered list as JSON for each code and period. Replace the same quarter on refresh and read the newest period first. |
| Display | `templates/watchlist_info.html` | Shareholders section | Jinja → shared refresh form | Display percentages in the units returned by AKShare, distinguish zero from missing values and show a warning on failed refresh. |

## FR-14 — Annual Reports

| Flow | File | Method | Relationship | Responsibility |
|---|---|---|---|---|
| Open | `company_service.py` | `get_section()` → `get_annual_reports()` | CompanyService → CompanyProfileRepository | Read the cached list first. Respect the server's fetch_if_missing flag on a failed refresh redirect. |
| Refresh | `company_service.py` | `refresh_annual_reports()` | CompanyService → AKShareClient | Build the announcement date range, sort newest first and save only a nonempty list. |
| Query | `akshare_client.py` | `get_annual_reports()` | AKShareClient → `stock_zh_a_disclosure_report_cninfo()` | Use the six-digit code, 沪深京 and 年报. Extract 公告标题, 公告时间 and 公告链接 from the returned records. |
| Cache | `company_profile_repository.py` | `get_annual_reports()`, `save_annual_reports()` | SQLite → `annual_reports` | Store one JSON list and update time per code, shared across categories. |
| Display | `templates/watchlist_info.html` | Annual Reports section | Jinja → existing refresh route | Show dated links, the last successful update and a message when the lookup fails. |

## FR-15 — Research reports

| Flow | File | Method | Relationship | Responsibility |
|---|---|---|---|---|
| Open | `company_service.py` | `get_section()` → `get_research_reports()` | CompanyService → CompanyProfileRepository | Read SQLite first. Respect fetch_if_missing to avoid a second lookup after a failed refresh. |
| Refresh | `company_service.py` | `refresh_research_reports()` | CompanyService → AKShareClient | Request the selected company and save only a nonempty result with a local timestamp. |
| Query | `akshare_client.py` | `get_research_reports()` | AKShareClient → `stock_research_report_em()` | Read 报告名称, 机构, 日期 and 报告PDF链接 from each record. Keep Eastmoney PDF links and convert dates to ISO text. |
| Cache | `company_profile_repository.py` | `save_research_reports()`, `get_research_reports()` | Repository → SQLite `research_reports` | Store one row per code, title, institution and date so partial responses preserve earlier reports. Fill missing links on conflict and sort by date when reading. |
| Display | `templates/watchlist_info.html` | Research section | Jinja → shared report list | Reuse the annual report layout and existing section refresh route. Show the institution and PDF availability for research. |

## FR-16 — Market Links

| Flow | File | Method | Relationship | Responsibility |
|---|---|---|---|---|
| Select | `financial_app_server.py` | `watchlist_info()` | Server → CompanyService | Check membership and use `REFRESHABLE_SECTIONS` for the button and POST validation. |
| Build | `company_service.py` | `get_broker_info()` | CompanyService → BrokerLinkBuilder | Create a builder for the saved code and return URLs without AKShare calls or a link cache. |
| Format | `broker_link_builder.py` | `get_ths_url()`, `get_xueqiu_url()` | BrokerLinkBuilder → URL strings | Keep the plain code for Tonghuashun. Xueqiu checks 4, 8 and 92 for BJ before 6 and 9 for SH. The remaining codes use SZ. |
| Chart | `broker_link_builder.py` | `get_tradingview_url()` | BrokerLinkBuilder → TradingView | Use `/chart/?symbol=<code>` so the link needs no private layout access. |

## FR-17 — Company notes

| Flow | File | Method | Relationship | Responsibility |
|---|---|---|---|---|
| Open | `financial_app_server.py` | `watchlist_info()` | FinancialAppServer → NoteRepository | Check membership, then load notes directly by code. Notes are local and have no external lookup or refresh. |
| List | `note_repository.py` | `list_notes()` | SQLite → `watchlist_info.html` | Sort by creation time and then ID, newest first. Native HTML details expand the escaped plain text. |
| Write | `financial_app_server.py` | `save_note()` | Server → `note_form.html` → NoteRepository | GET shows the shared editor. POST rejects blank fields and redirects to Notes after saving. |
| Persist | `note_repository.py` | `_connect()`, `get_note()`, `add_note()`, `update_note()` | NoteRepository → SQLite notes table | Store ID, code, title, content and created_at. Scope lookups and edits to code and ID. Preserve creation time. |
| Delete | `financial_app_server.py` | `delete_note()` | Server → `NoteRepository.delete_note()` | Require a confirmed POST for a saved company. Delete only the matching code and note ID. |

## FR-18 — Market sentiment

| Flow | File | Method | Relationship | Responsibility |
|---|---|---|---|---|
| Browse | `financial_app_server.py` | `sentiment()` | FinancialAppServer → MarketSentimentService → MarketRepository | Render the menu or saved history in `sentiment.html` without network calls. |
| Refresh | `financial_app_server.py` | `refresh_sentiment()` | FinancialAppServer → MarketSentimentService | Validate the POST date, refresh one indicator and redirect to its history. |
| Backfill | `market_sentiment_service.py` | `target_date()`, `fill_gaps()` | Flask and CLI → MarketSentimentService | Check 14 calendar days per indicator. Skip weekends and saved rows. Continue after empty holiday responses. Use a 16:00 Shanghai cutoff to avoid intraday totals. |
| Schedule | `collect_sentiment.py` | `collect()` | systemd timer → service unit → Python → MarketSentimentService | Fill missing weekdays independently of Flask. An explicit date refreshes both indicators. |
| Fetch | `akshare_client.py` | `get_market_amounts()`, `get_limit_up_pools()` | AKShareClient → SSE, SZSE and Eastmoney | Read both exchange reports and both pools. Retry the Shenzhen workbook over HTTPS if AKShare fails. |
| Calculate | `market_sentiment_service.py` | `refresh()`, `_update_amount()`, `_update_break_rate()` | MarketSentimentService → AKShareClient and MarketRepository | Convert Shanghai turnover to yuan. Check distinct, disjoint pools, retry inconsistent data once and divide failed by total limit-ups. Skip empty pools. |
| Store | `market_repository.py` | `save_amount()`, `save_break_rate()`, `list_amounts()`, `list_break_rates()` | MarketRepository → SQLite | Store yuan and fractional rates by date in separate market_amount and market_break_rate tables in watchlists.sqlite3. |

## FR-19 — Gap stock sources

| Flow | File | Method | Relationship | Responsibility |
|---|---|---|---|---|
| Select | `financial_app_server.py` | `selected_period()`, `gap_stocks()` | FinancialAppServer → GapStockRepository | Default the GET parameter to yg, validate it against SOURCES and sort the filtered events by gain, then newest announcement. |
| Read | `gap_stock_repository.py` | `load_stocks()` | GapStockRepository → quarterly JSON | Supply yg in memory for missing 来源 keys. The repository defaults to all so find_stock() and get_stock() can still locate KB and BG records. |
| Display | `templates/gap_stocks.html`, `static/css/gap_stocks.css` | GET form and table | Flask → Jinja | Preserve the source selection, show text and color for each source and count events even when a stock appears twice. |


## FR-21 — PostgreSQL storage

The repository descriptions for FR-05 through FR-20 record the original SQLite
implementation. FR-21 uses the following storage flow.

| Flow | Python files | Functions or methods | Relationship and responsibility |
| --- | --- | --- | --- |
| Initialize an empty database | `database.py`, `schema.sql` | `initialize()`, `connect()` | Build all tables and seed default watchlists in a single transaction. Initialize separately from requests so opening a page performs no schema changes. |
| Connect | `financial_app_server.py`, `collect_sentiment.py`, `database.py` | `FinancialAppServer` repository accessors, `main()`, `connect()` | Both entry points pass database configuration to their repositories. The shared helper reads `DATABASE_URL` when no URL is injected. Each repository operation opens a connection which commits on success, rolls back on error, and closes at scope exit. |
| Manage watchlists | `watchlist_repository.py` | `list_categories()`, `add_category()`, `delete_category()`, `save_stock()` | The watchlist identity position preserves creation order. A foreign key cascades membership deletion and prevents orphan entries. |
| Manage notes | `note_repository.py` | `add_note()`, `get_note()`, `update_note()`, `delete_note()` | PostgreSQL generates and returns the ID through `RETURNING`. The identity accepts explicit IDs for the future import. |
| Cache company data | `company_profile_repository.py` | `get_info()`, `save_info()`, and report read/write methods | Preserve text JSON snapshots and targeted conflict updates so service and template data formats stay consistent. |
| Persist sentiment | `market_repository.py` | `save_amount()`, `save_break_rate()`, `list_amounts()`, `list_break_rates()` | Flask and the collector share date-keyed histories. Double precision preserves the original SQLite floating-point precision. |
| Isolate tests | `tests/conftest.py` | `database_factory()`, `database_url()` | Give each database test its own PostgreSQL schema and clean it up after the test. |


## FR-22 — SQLite data import

| Flow | Python files | Functions or methods | Relationship and responsibility |
| --- | --- | --- | --- |
| Snapshot | `migrate_sqlite.py` | `read_snapshot()` | SQLite's backup API copies a consistent view into memory from a read-only connection. Missing tables from SQLite's lazy initialization count as empty. Explicit column mappings and boolean conversion preserve the expected PostgreSQL values. |
| Compare | `migrate_sqlite.py`, `database.py` | `migrate()`, `read_table()`, `connect()` | A table lock allows readers while serializing writers during the merge. Primary keys identify matching records and conflicts. Cache comparison excludes the fetch timestamp so identical content keeps its PostgreSQL timestamp. Existing PostgreSQL records stay in place, and new watchlists append in source order. |
| Write and verify | `migrate_sqlite.py` | `insert_rows()`, `read_table()`, `migrate()` | Insert watchlists before memberships. Compare all rows in each table with the planned merge before committing. Set the next note ID above the imported IDs and historical SQLite allocation when required. |
| Invoke | `migrate_sqlite.py` | `main()` | Use `DATABASE_URL` for the initialized target. Preview by default and apply only with `--apply`. |
