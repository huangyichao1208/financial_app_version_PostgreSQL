# Rebuild handoff

**Current phase — FR-22 complete. The local SQLite snapshot was imported into the active PostgreSQL `financial_app` database.**

**Next step — FR-23: prepare PostgreSQL and Flask on the old desktop for a parallel Tailscale deployment check.**

## FR-22 — 2026-12-27

- Backed up the active local `financial_app` database to `/private/tmp/financial-app-fr22.eFtLLnjZ/financial_app.dump` before importing. Verified the backup archive could be listed.
- The preview found 16 matching cache entries whose only difference was `fetched_at`. The importer now keeps PostgreSQL timestamps for matching cache content and still rejects differences in the data itself.
- The second preview succeeded. Applied 33 new rows, then verified that 富瀚微 (300613) remained in Information Gap and both sentiment histories contained 11 dates. A post-import preview found zero pending rows. The SQLite hashes were unchanged.
- All 101 tests passed on PostgreSQL 18.7 with the two existing py_mini_racer warnings. The FR-22 code and document changes are uncommitted.

- The SQLite files in the original and PostgreSQL workspaces matched byte for byte. The local snapshot contains 54 rows across nine tables and no surviving notes. The importer reads it through SQLite's read-only backup API.
- An isolated PostgreSQL 18.7 trial database reused four identical default watchlists, inserted 50 rows and verified every table. A second apply inserted zero rows. Flask served the imported stock and both 11-day histories without calling AKShare.
- All 100 tests passed with the two existing py_mini_racer warnings. Migration coverage includes dry run, existing PostgreSQL-only records, conflicting records, rollback, leading-zero codes, Chinese note text, preserved note IDs and the next generated ID.
- Changes are uncommitted. The active `financial_app` database and original SQLite files were not modified in this trial.

## FR-21 — 2026-12-27

- Replaced SQLite in the four repositories with Psycopg. Added an explicit initializer for nine tables and four default watchlists. Flask and the sentiment collector share `DATABASE_URL`.
- Verified all 97 existing tests against isolated schemas in a temporary local PostgreSQL 19 beta instance. Two existing py_mini_racer deprecation warnings remain.
- Initialized a separate empty app database with `uv run database.py`. The collector entry point saved both indicators using mocked AKShare responses. Flask started with the normal command and served the home page and saved break rate over loopback.
- The temporary database was used only for FR-21 verification. A persistent local database and the Linux deployment have yet to be configured. The original SQLite file is reserved for FR-22.
- FR-21 was committed as `53a3575`. The existing `.gitignore` and `studynotes/notes.md` edits were preserved. The previous handoff described the responsive layout as uncommitted. It was already committed as `c052d10`.

## Mobile watchlists — 2026-12-26

- Stack stock rows into cards on phones and wrap long names at all widths.
- All 97 tests passed. Chrome checks at 10 widths from 240 to 1024 px found no horizontal overflow with forms open or closed. Physical devices remain untested.

## FR-19 — 2026-12-24

1. Filter gap stocks by YG, KB, BG or All. Older records default to YG.
2. Show each event with its source and keep watchlist searches independent of the filter.

## FR-18 — 2026-12-21

1. Open Market Sentiment below Net Profit Gap Stocks to view turnover and limit-up break rates.
2. Refresh a selected date and browse saved history and trends.
3. Fill gaps across 14 calendar days from each page or automatically for both indicators on Linux.

## FR-17 — 2026-12-21

1. Create, read, edit and delete multiple plain-text notes per company.
2. Share notes across watchlists by stock code and keep the newest notes first.

## FR-16 — 2026-12-21

1. Generate Tonghuashun, Xueqiu and TradingView links with `BrokerLinkBuilder`.
2. Replace Broker Interface with Market Links and use only the public TradingView chart.

## FR-15 — 2026-12-21

1. Display Eastmoney research reports with titles, institutions, dates and PDF links.
2. Cache reports by stock code and merge new results on Refresh.

## FR-14 — 2026-12-21

1. Show linked annual reports and summaries from CNInfo, newest first.
2. Cache the list by stock code and support manual Refresh.

## FR-13 — 2026-12-21

1. Show the top ten shareholders from the latest available quarterly report.
2. Cache reports across watchlists and keep saved data when Refresh fails.

## FR-12 — 2026-12-21

1. Encapsulate Flask routes in `FinancialAppServer` and share one AKShare client per server.
2. Keep all 11 route entries unchanged, including Flask's static route.
3. Start the renamed server with `uv run financial_app_server.py`.
4. Replace `constants.py` with `CompanyService.SECTIONS` and `GapStockRepository.QUARTERS`.

## FR-11 — 2026-12-21

1. Create watchlists on the homepage without editing `constants.py`.
2. Click a company in Gap Stocks to choose a watchlist or cancel.
3. Delete any default or custom watchlist after confirmation.
4. The `WatchlistRepository` class now manages categories in SQLite.

## Current state

- FR-19 passed 97 tests with two warnings. Flask checks verified all four filters across nine local files, including 400 legacy records and 38 mixed-source Q3 records. KB used mock data for positive matches. Browser appearance remains unchecked. Linux timer deployment from FR-18 remains unverified.

- FR-18 passed 91 offline tests including the Shanghai cutoff and a simulated long holiday for both indicators with two existing py_mini_racer warnings. Live temporary SQLite checks covered both indicators via CLI and Flask. Browser turnover succeeded. An inconsistent stock pool triggered the failure message. After adding one retry, the Flask POST and cached GET passed. Linux systemd execution remains unverified on macOS.

- FR-17 passed 71 offline tests with two existing py_mini_racer warnings. A browser check with temporary SQLite verified creating a multiline Chinese note, reading it, editing the title without changing the timestamp and confirming deletion. No known FR-17 blockers.

- FR-16 passed 66 offline tests with two existing py_mini_racer warnings. For 605189, the browser opened the correct company on Tonghuashun, Xueqiu and TradingView's public chart. Roger confirmed the public chart opens.

- FR-15 passed 60 offline tests with two existing py_mini_racer warnings. A live Flask check with temporary SQLite rendered two reports for 920019, then returned the same page with external lookup disabled. Both links returned HTTP 200 and PDF headers. Browser layout remains unchecked.

- FR-14 passed 58 offline tests with two existing py_mini_racer warnings. A live Flask check loaded 12 announcements for 300014 into temporary SQLite. The second visit returned identical HTML with API calls disabled. External links have not been opened in a browser.

- FR-13 passed 56 offline tests with two existing py_mini_racer deprecation warnings. A live Flask test with temporary SQLite loaded 10 records for 002648 for 2026-09-30 and returned identical HTML on reopening with external lookup disabled. Browser layout remains unchecked. No known blockers.

- FR-12 passed all 49 existing tests plus two new tests for server isolation and client injection. Two py_mini_racer deprecation warnings remain. Flask route listings matched before and after the refactor. No known FR-12 blockers.
- FR-11 JavaScript syntax and git diff checks passed. Browser verification with temporary SQLite created 科技 / AI, canceled one selection and saved 鼎捷数智 (300378) to the new list. Automated tests cover deletion, recreating a list with the same name and the empty state. No known FR-11 blockers.
- The earlier FR-10 browser check of refresh controls remains outstanding. Automated tests cover that flow.
- AKShare 1.20.82 is installed and locked. External matching accepts six-digit codes only. Info caches five fields by stock code with manual Refresh, and Shareholders caches quarterly reports.
- FR-10 uses one section refresh route. Info, Shareholders, Annual Reports and Research fetch data. Market Links and Notes have no refresh action.
- FR-09 live Flask checks on a temporary database added 600030 and 000066 and verified five populated fields for each.
- An earlier Work in progress stash contains the old popup version. Leave it untouched.

## Milestones

- 2026-12-16 — Reviewed original app, established handoff, drafted requirements and implemented the confirmed single-quarter view.

- Configured pytest to include the project root in its import path. Both pytest and python -m pytest passed all three tests.

- 2026-12-17 — Converted homepage tests to pytest with tmp_path and monkeypatch. All three passed. Use `uv run pytest`.
- 2026-12-17 — Added FR-02 period selection using a GET form and validated query parameters.
- 2026-12-17 — Added FR-03 gap gain sorting with newest announcements first for ties.
- 2026-12-18 — Implemented FR-04 quarterly company details and return navigation.
- 2026-12-18 — Added FR-05 categorized watchlists with SQLite persistence and isolated tests.
- 2026-12-18 — Changed watchlist labels and search placeholder to English. Company names and category IDs remain unchanged.
- 2026-12-19 — Extracted WatchlistRepository without changing the schema or routes. Added a standalone update and persistence test.
- 2026-12-19 — FR-06 moved watchlists to the homepage and removed the redirect for old quarterly URLs.
- 2026-12-19 — Aligned index.html with My Watchlists and gap_stocks.html with quarterly research. Updated navigation, tests and study examples.
- 2026-12-19 — FR-07 added inline feedback for unmatched stocks and watchlist company previews.
- 2026-12-19 — Moved the six placeholder messages into CompanyService methods. External integrations remain deferred.
- 2026-12-20 — FR-07 split CSS into base.css and four page stylesheets. All 23 tests passed. Flask checks verified stylesheet order and CSS responses on all four pages. Browser appearance has not been checked after the split.
- 2026-12-20 — FR-08 replaced watchlists.py with StockMatch, grouped quarter, watchlist and company section labels in constants.py and added the AKShareClient stub.
- 2026-12-20 — FR-09 enabled CNInfo and THS lookups and the five-field Company Info panel.
- 2026-12-20 — Updated Company Info to a pale green panel with white cards and dark green labels.
- 2026-12-20 — FR-09 added CompanyProfileRepository and manual Refresh. Temporary SQLite test for 600030 measured 3749 ms on first load and 1 ms on cached GET with both network methods blocked.
- 2026-12-20 — FR-09 documentation now maps class and function relationships in a table and groups requirements into Added and Changed lists. Follow this format for future features.
- 2026-12-20 — FR-09 introduced GapStockRepository and renamed the finder and profile repository to StockFinder and CompanyProfileRepository. Verified all eight quarterly files, 400 records and both sort directions for each list.

- 2026-12-20 — Implemented FR-10 shared section refresh with category and section preserved after redirect.
- 2026-12-21 — Committed FR-11 and implemented FR-12 server encapsulation locally.
- 2026-12-21 — Implemented FR-13 shareholder lookup, SQLite caching and manual refresh.
- 2026-12-21 — Implemented FR-14 annual report links, caching and refresh.
- 2026-12-21 — Implemented FR-15 research reports, PDF links and manual refresh.
- 2026-12-21 — Implemented FR-16 Market Links with one public TradingView link.
- 2026-12-21 — Implemented FR-17 company notes with NoteRepository and a shared editor.
- 2026-12-21 — Implemented FR-18 daily market history, manual refresh and Linux timer files.
- 2026-12-21 — Extended both indicators to a shared 14-day backfill with manual and scheduled entry points.
- 2026-12-24 — Implemented FR-19 source filtering and legacy JSON support.
- 2026-12-26 — Verified responsive watchlist navigation, forms and stock cards.
- 2026-12-27 — Completed FR-21 PostgreSQL conversion and empty-database verification on macOS.
- 2026-12-27 — Verified the FR-22 SQLite importer against an isolated PostgreSQL 18.7 database.
- 2026-12-27 — Imported and verified the SQLite snapshot in the active local PostgreSQL database.
