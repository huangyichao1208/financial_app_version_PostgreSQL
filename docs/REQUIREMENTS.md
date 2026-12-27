# Financial App Version 1 — Requirements

**FR-01 scope confirmed and implemented.** Roger supplies the quarterly JSON file. The app reads it without generating or modifying it.

## 1. Purpose

Help an individual investor review quarterly stock lists, choose companies to research and keep research notes over time.

## 2. First milestone — Review one quarter

As an investor, I want to see which companies had the largest gap gains for a reporting quarter so I can decide which companies to investigate first.

The first milestone covers a read-only view of the configured reporting quarter. Quarter selection, changing the sort order and opening a company profile are candidates for later steps.

### FR-01 — Display Net Profit Gap Stocks

- Show the reporting year and quarter alongside the list.
- Show each listed company's name, six-digit stock code, announcement date and gap gain. Preserve leading zeros in codes.
- Display gap gains as signed percentages with two decimal places. Sort by gain from highest to lowest, then by most recent announcement for equal gains.
- Use the reporting period assigned to the list. An announcement can occur after the quarter ends.
- Distinguish an unavailable quarterly list from an available list with no companies.

### Acceptance examples

Given a 2026 Q2 list containing only the following three records, opening the gap stocks page shows **2026 Q2** and these entries in this order.

| Company | Stock code | Announcement date | Gap gain |
| --- | --- | --- | ---: |
| 富瀚微 | 300613 | 2026-07-31 | +15.60% |
| 同宇新材 | 301630 | 2026-08-26 | +14.10% |
| 卫星化学 | 002648 | 2026-06-23 | +9.60% |

These examples come from the original app's `data/gapstocks/gapstock_20260630.json`. The third record stores the gain as `0.096`.

| Additional case | Expected result |
| --- | --- |
| Two companies have equal gains and announce on July 10 and July 12 | The July 12 entry appears first. |
| The quarter has no data source | The page says no data source is available for this period. |
| The list exists but contains an empty array | The page says there are no companies in this period. |

## FR-02 — Choose a reporting period

Select a year and quarter and press Apply to display only that quarter's records. Keep the selection visible and preserve FR-01 ordering and formatting.

- Opening `/gap-stocks` defaults to the configured file (currently 2026 Q2, 111 companies).
- Offer years found in the supplied files plus the default year. Offer Q1 through Q4 for each year.
- Selecting 2025 Q3 shows 23 companies with the current files. Reloading keeps that selection.
- Selecting 2024 Q2 shows the missing-source message and no stale rows.

## FR-03 — Sort by gap gain

- Choose Highest first (default) or Lowest first and press Apply. Keep the year and quarter selected and show the direction in the column heading.
- Keep the chosen direction when applying another period or reloading the resulting URL.
- For equal gains, show newer announcements first in either direction. For example, two 9.60% entries dated April 12 and April 10 stay in that order even when they move above a 15.60% entry.
- Reject unsupported sort values with HTTP 400.

## FR-04 — View a company's quarterly details (replaced by FR-11)

- Select a company name to open its record for the displayed quarter. Show its name, six-digit code, reporting period, announcement date and signed gap percentage.
- For example, opening 卫星化学 in 2026 Q2 shows 002648, 2026-06-23 and +9.60%.
- Back to Net Profit Gap Stocks restores the year, quarter and sort direction.
- An absent company or missing quarterly file returns HTTP 404 on the detail page. Invalid filters return HTTP 400.
- This step uses only quarterly JSON. Rich profiles, reports and notes remain future work.

## FR-05 — Manage categorized watchlists

- Open My Watchlists at `/` and switch between Information Gap, Resource Companies, National Champions and Recent IPOs.
- Add a stock from the quarterly list or enter a six-digit code or exact company name from the quarterly files.
- Show one row per code in each category. Saving 002648 twice in resources leaves one row. The same code can also appear in information gap.
- Persist memberships across restarts. Removing a membership affects only that category and leaves quarterly files unchanged.
- Show an empty state for a new category and guidance when a lookup fails.

## FR-06 — Watchlists homepage

My Watchlists is now the homepage.

## FR-07 — Watchlist lookup and company previews

Show an inline notice when a lookup fails. Keep existing rows visible. The link in the Information column opens six company sections.

Keep shared styles in base.css and page-specific styles in a separate CSS file for each template.

## FR-08 — Stock lookup order and shared constants

Search quarterly JSON files first. Only unmatched six-digit codes reach the AKShare client. Keep the inline notice when neither source finds a stock.

FR-08 originally used `constants.py` to manage `QUARTERS`, `CATEGORIES` and `COMPANY_SECTIONS` in one place.

## FR-09 — Company Info

### Added

- Introduce `GapStockRepository` to manage available years, quarterly lists, single-quarter details and local stock lookup.
- Cache company profiles by stock code across watchlists and app restarts. Reopening a saved profile makes no AKShare requests.
- Show the last update time and a **Refresh** button at the top right of Company Info.
- Preserve saved values when a refresh returns partial data. If both sources fail, keep the saved profile and timestamp and show a warning.

### Changed

- Rename `StockMatch` to `StockFinder` and `CompanyRepository` to `CompanyProfileRepository`. Keep `WatchlistRepository` for category memberships.
- Move quarterly JSON reads out of `financial_app_server.py`. Company details use the selected quarter. Watchlist lookup searches newest first.
- **Add stock** now checks CNInfo and then THS when a six-digit code is missing from local JSON. Exact name searches stay local. A confirmed THS match without a name displays “Name unavailable”.
- **Info** now shows Main Business, Product Names and Business Scope from THS, plus Registered Address and Office Address from CNInfo. Show “Unavailable” for missing fields. The other five sections remain previews.

## FR-10 — Shared section refresh

### Added

- Show Refresh on Shareholders, Annual Reports, Research and Broker Interface. Until their data sources are ready, show a message on the selected section without fetching or changing company data.

### Changed

- Use one Refresh action for all data sections. Return to the same category, stock and section. Keep the existing Info cache and failure handling. Exclude user-written Notes.

## FR-11 — Watchlist management and direct selection

### Added

- Create a named watchlist from My Watchlists and open it immediately. Keep watchlists and their memberships across restarts, including empty lists.
- Trim names and reject blank or duplicate names, ignoring case. Show the error on the current list.
- Allow deletion of any watchlist, including the four original lists. Show its name and membership count before confirmation. Cancel leaves all data unchanged.
- Delete only the selected list and its memberships. Preserve other lists and cached profiles. Allow reuse of the deleted name.
- Open the first remaining list on the homepage. When none remain, show the creation form and keep Gap Stocks readable with a link to create a list.

### Changed

- Selecting a company in Gap Stocks opens a watchlist picker showing the company name and code. Cancel leaves the filters, order and memberships unchanged.
- Choose a default or custom watchlist and click Add to save the company and open that list. Repeated additions keep one row per code.
- Remove the quarterly detail page. Keep all six sections and category-specific navigation for saved companies.

## FR-12 — Flask server class

### Added

- Allow separate server instances to use their own configuration and an optional test client for external data.

### Changed

- Organize Flask setup, route registration and request handlers in `FinancialAppServer`.
- Keep all URLs, HTTP methods, endpoint names, templates and database tables unchanged.
- Use `financial_app_server.py` as the entry point for the server and tests.
- Remove `constants.py` and keep section and quarter labels on `CompanyService` and `GapStockRepository` respectively.

## FR-13 — Top shareholders

### Added

- Show up to ten shareholders with rank, name, shares held, holding ratio, change ratio and remark. Show the report date separately from the local update time.
- Search completed quarters newest first in the current year and five preceding years. Skip empty or failed lookups and stop at the first report with named shareholders.
- Cache reports in SQLite by stock code and period. Reuse them across watchlists and restarts.

### Changed

- Replace the Shareholders preview with a table and enable the shared Refresh action. Keep the latest saved report if the update fails. With no saved report, show a retry message.

## FR-14 — Annual Reports

### Added

- List CNInfo annual report announcements, including summaries, from January 1 five years ago through today. Show the title and publication date, newest first.
- Open available CNInfo links in a new tab. Keep titles readable when a link is missing.
- Save successful results and the local update time by stock code in SQLite across watchlists and restarts.

### Changed

- Replace the Annual Reports preview with the list and enable Refresh. Keep the previous list and timestamp if a refresh fails or returns no usable records. Show a retry message when no saved data exists.

## FR-15 — Research reports

### Added

- List Eastmoney research reports by publication date, newest first. Show each title, institution and date. Open available PDFs in a new tab and label missing links.
- Save reports in SQLite across watchlists and restarts. Identify each report by stock code, title, institution and date.

### Changed

- Replace the Research preview with the saved list and enable Refresh. Merge new reports and fill missing links without losing existing reports or links.
- Keep saved data after empty or failed requests. Show a retry message if nothing has been saved.

## FR-16 — Market Links

### Added

- Open Tonghuashun, Xueqiu and TradingView in new tabs for the selected company. Preserve leading zeros and add BJ, SH or SZ only for Xueqiu.
- Show one link labeled TradingView that opens the public chart for the selected code.

### Changed

- Replace the Broker Interface preview with Market Links. Keep `section=broker` and the original watchlist navigation. Remove Refresh for locally generated links.

## FR-17 — Company notes

### Added

- Create multiple plain-text notes per stock. Require a title and body, keep line breaks and display the local creation time.
- Show the newest notes first. Expand a title to read the body, edit the text or confirm deletion. Cancel leaves saved data unchanged.
- Share notes across categories by stock code. Removing a watchlist membership keeps the company's notes. Deleting a note removes it across categories.

### Changed

- Replace the Notes preview with a persistent SQLite list. Return to the original category and company after saving or deleting. Notes has no Refresh action.

## FR-18 — Market sentiment

### Added

- Show Shanghai, Shenzhen and combined daily stock turnover in 100 million yuan.
- Show closed and failed limit-up counts and the failed share of their combined total.
- Display saved days newest first and chart up to 20 recent entries when at least two exist.
- Refresh one indicator by date. Keep previous values if the source fails validation.
- Check 14 calendar days for missing weekdays, continuing past holidays. Include today from 16:00 Shanghai time, otherwise end yesterday.
- Fill gaps for one indicator from its page or both via the Linux user timer at 10:00 Vancouver time.

### Changed

- Add Market Sentiment below Net Profit Gap Stocks on the watchlist homepage.

## FR-19 — Gap stock sources

### Added

- Filter by YG (default), KB, BG or All alongside year, quarter and gap gain order. Reject unsupported source values with HTTP 400.
- Display a labeled source badge for each event. Keep separate announcements for the same stock and sort the filtered records together.

### Changed

- Treat a missing `来源` field as `yg` without changing existing JSON files.
- Count matching records and distinguish an empty selection from a missing file. Watchlist lookup continues to search every source.

## FR-20 — add a github link in README.md

## Mobile watchlists

### Changed

- Keep navigation, forms and stock actions accessible without horizontal scrolling. Display each stock as a card at widths up to 600 px.


## FR-21 — PostgreSQL storage

### Added

- Initialize an empty PostgreSQL database with nine tables and four default watchlists using `uv run database.py`.
- Verify application behavior against isolated schemas in a dedicated PostgreSQL test database.

### Changed

- Use `DATABASE_URL` for Flask and the sentiment collector. Keep `uv run financial_app_server.py` as the web entry point.
- Preserve watchlist ordering and membership, note IDs and company scoping, cache refresh behavior, and daily sentiment history on PostgreSQL.
- Import existing SQLite records in FR-22. Quarterly gap-stock records continue to load from JSON.


## FR-22 — SQLite data import

### Added

- Preview an import from a consistent read-only SQLite snapshot into an initialized PostgreSQL database. Report source, new and final row counts for all nine app tables.
- Apply the import in one transaction and verify each row against the expected result. Preserve identical matches and PostgreSQL-only records. Keep the PostgreSQL fetch timestamp when the rest of the cache row matches. Reject differing content with the same key and roll back if verification or a write fails.
- Preserve stock codes as text, the source order of new watchlists, existing note IDs and the SQLite note ID high-water mark.
- Verify the real SQLite snapshot against a separate PostgreSQL database before importing into the active database.
