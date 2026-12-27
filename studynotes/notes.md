# Related knowledge
## 1 python project management: virtual environments and dependency management
1. Modern project management
```py
# Initialize a Python project, generating pyproject.toml
uv init

# Add dependencies manually
# Installs dependencies and updates pyproject.toml and uv.lock.
uv add flask pandas

# Alternatively, import existing dependencies
uv add -r requirements.txt

# After moving to another computer
uv sync

# Run the application
uv run app.py
```

- uv.lock records exact transitive dependencies. For example, pyproject.toml lists flask, while uv.lock pins the resolved versions of both flask and its dependency jinja2. 
---
2. How to transit from the old requirements.txt to this modern method
```py
uv init --bare
uv add -r requirements.txt
rm -rf .venv
uv sync
uv run app.py
rm requirements.txt
```
---
## 2 Git Initialization and Github Integration
1. terminal command
```bash
# type "history | grep git" to show the following commands

git init
git add .
git commit -m "Initialize project structure"
git branch -M main

# type "github new repository" in Google
# creage a new repository, whose default name is origin, and its branch is main

git remote add origin https://github.com/huangyichao1208/financial_app_version1.git
git push -u origin main
```
---

## 3 pathlib — Path Class

```python
from pathlib import Path

path = Path("data/gapstocks/gapstock_20260630.json")
```

| Property / Method | Type | Description |
|---|---|---|
| `path.parent` | Property | Returns the parent directory. |
| `path.stem` | Property | Returns the file name without its final extension. |
| `path.suffix` | Property | Returns the final file extension. |
| `path.glob(pattern)` | Method | Finds paths matching the specified pattern. |
| `path.write_text()` | Method | Writes a string to a file. |

1. Notes:
- Properties are accessed without parentheses.
- Methods are called with parentheses.
- `.parent`, `.name`, `.stem`, and `.suffix` work even if the file does not exist.

---
## 4 Git — Switching to a Historical Version
```bash
# 1. View commit history
git log --oneline

# 2. Temporarily save uncommitted changes, including untracked files
git stash push -u -m "Work in progress"

# 3. Switch to a historical commit
git switch --detach <commit_id>

# 4. Return to the main branch
git switch main

# 5. Restore stashed changes
git stash pop
```
---

## 5 HTML Elements — Stock List Page

| Element | Purpose |
|---|---|
| `<form>` | Collect and submit user input |
| `<label>` | Describe a form control |
| `<select>` | Create a dropdown menu |
| `<option>` | Define an option in a dropdown menu |
| `<button>` | Create a clickable button |
| `<table>` | Display tabular data |
| `<thead>` | Group table header rows |
| `<tbody>` | Group table body rows |
| `<tr>` | Define a table row |
| `<th>` | Define a table header cell |
| `<td>` | Define a table data cell |

### Important HTML Attributes

| Attribute | Purpose |
|---|---|
| `class` | Assign CSS classes to an element |
| `id` | Uniquely identify an element |
| `name` | Define the form parameter name |
| `value` | Define the form parameter value |
| `selected` | Specify the initially selected option |
| `method="get"` | Submit form data through the URL query string |
| `action="/"` | Specify the form submission destination |
| `type="submit"` | Trigger form submission |

---

## 6 Flask — Query Parameters and Default Values

```python
date = "20260630"

year = request.args.get("year", date[:4])
quarter = request.args.get("quarter", date[4:])
```
- Workflow

```text
User clicks Apply (type="submit")
        ↓
Browser submits form (method="get")
        ↓
Browser constructs query string
        ↓
HTTP GET /gap-stocks?year=2025&quarter=0630&sort=desc
        ↓
Flask creates Request Object
        ↓
Flask calls gap_stocks(), which calls selected_period()
        ↓
request.args.get(key, default)
        ↓
Load the corresponding JSON file
        ↓
render_template() generates HTML
        ↓
Browser displays the updated webpage
```
- Why Default Values? \
When the user first opens the gap stocks page, the URL contains no query
parameters. Default values allow the application to display the
configured reporting period instead of receiving None.
---

## 7 some codes comment
```html
<!-- <option value="{{ year }}">{{ year }}</option> -->
<!-- Without the if condition, the dropdown defaults to the first option. -->
<option value="{{ year }}"{% if year == selected_year %} selected{% endif %}>{{ year }}</option>
```

```html
<tbody>
    {% for stock in stocks %}
      <tr>
        <th scope="row" lang="zh">
          <a href="{{ url_for('company', code=stock['股票代码'], year=selected_year, quarter=selected_quarter, sort=sort) }}">
            {{ stock["股票简称"] }}
          </a>
        </th>
        <td>{{ stock["股票代码"] }}</td>

<!-- - The `<a>` element creates a hyperlink. Clicking it normally
  triggers an HTTP GET request to the URL specified by `href`.
- `<tr>` defines a table row.
- `<th>` defines a table header cell.
- `<td>` defines a table data cell. -->
```

```html
<label>Quarter
      <select name="quarter">
        {% for code, label in quarters.items() %}
          <option value="{{ code }}"{% if code == selected_quarter %} selected{% endif %}>{{ label }}</option>
        {% endfor %}
      </select>
    </label>
<!-- code:0331
label:Q1
The browser displays the text content of the <option> element but submits its value attribute. -->
```
⬇️
```
1. User clicks Apply Button, form submission
2. Browser (as a client), constructs the URL: /gap-stocks?year=2026&quarter=0331&sort=desc
3. Browser sends an HTTP GET Request, sending URL and Query Parameters to Flask Server
4. Flask processes the request, creating a Request Object，and analyzing Query Parameters
5. Flask matches the route: @app.get("/gap-stocks")
6. Flask executes gap_stocks(), which calls selected_period()
7. selected_period() reads the query parameters
year = request.args.get("year", date[:4])
quarter = request.args.get("quarter", date[4:])
sort = request.args.get("sort", "desc")

8. Python processes the data: stocks = load_stocks(year, quarter)
9. Jinja2 generates new HTML: render_template("gap_stocks.html", ...)
10. Flask returns an HTTP Response
11. Browser renders the new page
```

---

## 8 Jinja2 Template Rendering

1. Before rendering (gap_stocks.html):

```html
<a href="{{ url_for('company', code=stock['股票代码'], year=selected_year, quarter=selected_quarter, sort=sort) }}">
    {{ stock["股票简称"] }}
</a>
```

2. After rendering:

```html
<a href="/company/002648?year=2024&amp;quarter=0630&amp;sort=asc">甲</a>
```

- This conversion is handled internally by the Jinja2 engine.
- `render_template()` returns the rendered HTML as a string.
- `client.get("/gap-stocks").get_data(as_text=True)` retrieves the rendered HTML, not the original template.

```py
# below is the related pytest codes
    query = "?year=2024&quarter=0630&sort=asc"
    gap_page = client.get("/gap-stocks" + query).get_data(as_text=True)
    assert 'href="/company/002648?year=2024&amp;quarter=0630&amp;sort=asc"' in gap_page
```
---

## 9 Initial directory structure

```text
financial_app_version1/
├── .gitignore
├── AGENTS.md
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── REQUIREMENTS.md
│   └── PROGRESS.md
└── studynotes/
    ├── README.md
    ├── courseSummary_first_2_terms.md
    └── notes.md
```
---

## 10 Flask: Port Already in Use

Error: `Address already in use — Port 5000 is in use.`

```bash
# Identify the process listening on port 5000
lsof -iTCP:5000 -sTCP:LISTEN

# Stop the process if it is an old Flask server
kill <PID>

# Restart the application
uv run app.py
```
---

## 11 Idea of introducing class in this project
1. OOP improves encapsulation, separation of concerns, maintainability, reusability, and testability by grouping related data and behavior into objects.

- For example, WatchlistRepository encapsulates database operations, allowing us to switch from SQLite to PostgreSQL with minimal changes to the rest of the application.

### Recommended OOP Architecture for Financial App

| Class | Responsibility | Design Pattern | Development Stage |
|---|---|---|---|
| `WatchlistRepository` | Manage database operations for categorized watchlists | Repository Pattern | FR-05 (Implemented) |
| `Database` | Centralize database connections and initialization | Dependency Injection | FR-06 |
| `NoteRepository` | Handle CRUD operations for research notes | Repository Pattern | FR-06 |
| `CompanyRepository` | Store and retrieve company profiles, shareholders and financial reports | Repository Pattern | Future |
| `StockRepository` | Manage quarterly stock data and database imports | Repository Pattern | Future |
| `AKShareClient` | Encapsulate external financial data requests and error handling | API Client Pattern | Future |
| `CompanyService` | Coordinate company data retrieval, processing and persistence | Service Layer Pattern | Future |
| `NoteService` | Manage research note validation and business rules | Service Layer Pattern | When needed |
| `MarketSentimentService` | Coordinate market turnover and break-rate calculations | Service Layer Pattern | Future |
| `MarketRepository` | Store and retrieve historical market sentiment data | Repository Pattern | Future |

### General Guidelines

| Scenario | Recommended Approach |
|---|---|
| Database operations | Repository Class |
| Database connection management | Database Class |
| External API communication | Client Class |
| Complex business logic | Service Class |
| Simple data transformation | Function |
| Simple mathematical calculation | Function |
| HTTP request and response handling | Flask Route |
| Structured data representation | Dataclass |

### Related OOP Principles

| Principle | Purpose |
|---|---|
| Encapsulation | Group related data and behavior into a single object |
| Abstraction | Hide implementation details behind a simple interface |
| Composition | Build complex objects by combining simpler objects |
| Dependency Injection | Provide dependencies externally to reduce coupling |
| Single Responsibility Principle (SRP) | Give each class one primary responsibility |
| Separation of Concerns (SoC) | Separate presentation, business logic and data access |

---


## 12 endpoint and route
```py
@app.post("/watchlists/<category>/<code>/remove") # post route
def remove_from_watchlist(category, code): # endpoint
# if "/watchlists/<category>/<code>/" is a unique route, the "remove" can be deleted
```

## 13 FJavaScript DOM Manipulation and Event Listener (FR-11)

- In gap_stock page, when click one company's name, the following action.

When the page loads, JavaScript uses querySelector() to locate the dialog and its form, then uses querySelectorAll() to retrieve all company buttons. A for...of loop registers a click event listener for each button. When the user clicks a company name, JavaScript resets the form using form.reset(), assigns the stock code to the hidden input, updates the dialog title using textContent, and opens the dialog using showModal(). Clicking Add submits the form through an HTTP POST request to Flask, while clicking Cancel calls dialog.close() without sending a request to the server.

```
Execution Flow
① Page loads
   Register event listeners for all company buttons.
        ↓
② User clicks a company name
   Trigger the click event listener.
        ↓
③ DOM Manipulation
   ├── form.reset()                Reset previous selections
   ├── form.elements...value       Assign stock code
   ├── textContent                 Update company title
   └── dialog.showModal()          Open the dialog
        ↓
④ User makes a decision
   ├── Add    → HTML Form → POST → Flask → SQLite
   └── Cancel → dialog.close() → No HTTP request
```

Key takeaway: JavaScript handles client-side interactions, while Flask handles server-side business logic and database operations.

--- 

## 数据库迁移
改动哪些文件？

| 文件 | 现在负责什么 | FR-21 改动思路 |
| --- | --- | --- |
| `watchlist_repository.py` | 保存自选股分组和分组里的股票 | 改用 PostgreSQL 连接，调整增删改查。验证能创建空分组，且同一只股票在同一分组里只保存一次。 |
| `note_repository.py` | 保存和编辑公司笔记 | 由 PostgreSQL 自动生成笔记编号，用 `RETURNING id` 取代 SQLite 的 `lastrowid`。 |
| `company_profile_repository.py` | 缓存公司基本资料、股东报告、年报和研报 | 调整连接和 SQL 参数，沿用 `ON CONFLICT` 更新逻辑，第一轮保留现有的 JSON 文本格式。 |
| `market_repository.py` | 保存和查询每日成交额、炸板率 | 调整连接和 SQL 参数，保留按日期查询和更新的逻辑，验证网页和定时采集脚本都能使用同一个数据库。 |

```bash
# 每次要这样，接可以启动post数据库
brew services run postgresql@18
用完先按 Ctrl+C 关 Flask，再运行 brew services stop postgresql@18 关数据库

"$(brew --prefix postgresql@18)/bin/createdb" financial_app # 在正在运行的 PostgreSQL 里创建一个叫 financial_app 的空数据库

export DATABASE_URL='postgresql://localhost/financial_app'
uv run database.py
uv run financial_app_server.py
```

- 如何查看post数据库，无图形界面
```sql
1 在 Terminal 新开一个标签页，用 psql 打开你的 financial_app 数据库：
"$(brew --prefix postgresql@18)/bin/psql" -h localhost -d financial_app

2 看到 financial_app=> 后，输入下面的查询，就能看到你刚加入的公司、股票代码和所属分组：
SELECT w.name AS watchlist, s.code, s.name AS company
FROM categorized_stocks AS s
JOIN watchlists AS w ON w.category = s.category;

3 
- \dt 查看所有表。
- SHOW data_directory; 查看 PostgreSQL 在 Mac 上存放数据的目录。
- \q 退出 psql。
```