from unittest.mock import Mock

import pytest

from akshare_client import AKShareClient
from financial_app_server import app
from company_service import CompanyService


@pytest.fixture
def client(tmp_path, database_url, monkeypatch):
    """Keep test data separate from personal watchlists."""
    path = tmp_path / "gapstock_20260630.json"
    path.write_text("""[
      {"股票简称":"卫星化学","股票代码":"002648","公告日期":"2026-06-23","跳空涨幅":0.096}
    ]""", encoding="utf-8")
    monkeypatch.setitem(app.config, "STOCK_FILE", path)
    monkeypatch.setitem(app.config, "DATABASE", database_url)
    monkeypatch.setattr(AKShareClient, "get_profile", lambda self, code: {})
    monkeypatch.setattr(AKShareClient, "get_business", lambda self, code: {})
    monkeypatch.setattr(AKShareClient, "get_shareholders", lambda self, code, period: [])
    monkeypatch.setattr(AKShareClient, "get_annual_reports", lambda self, code, start, end: [])
    monkeypatch.setattr(AKShareClient, "get_research_reports", lambda self, code: [])
    return app.test_client()


def test_add_by_code_and_name(client):
    """Adding the same company twice keeps one row across requests."""
    for query in ("002648", "卫星化学"):
        response = client.post("/watchlists/add", data={
            "category": "resources", "stock_query": query,
        })
        assert response.location == "/watchlists/resources"

    html = app.test_client().get("/watchlists/resources").text
    assert html.count("<td>002648</td>") == 1
    assert "卫星化学" in html


def test_remove_from_one_category(client):
    """Removing one membership leaves other lists and the JSON record intact."""
    for category in ("resources", "info_gap"):
        client.post("/watchlists/add", data={
            "category": category, "stock_query": "002648",
        })

    page = client.post("/watchlists/resources/002648/remove", follow_redirects=True)
    assert "No companies" in page.text
    assert "<td>002648</td>" in client.get("/watchlists/info_gap").text
    assert "<td>002648</td>" in client.get("/gap-stocks").text


def test_missing_stock(client):
    """Show only the inline lookup notice when lookup fails on an empty list."""
    page = client.post("/watchlists/add", data={
        "category": "recent_ipos", "stock_query": "111111",
    }, follow_redirects=True)
    assert "No match confirmed" in page.text
    assert "No companies" not in page.text
    assert "<dialog" not in page.text
    assert "manual_name" not in page.text
    assert "No companies" in client.get("/watchlists/recent_ipos").text


def test_invalid_watchlist_requests(client):
    """Reject unknown categories, malformed codes and removal via GET."""
    assert client.get("/watchlists/unknown").status_code == 404
    assert client.post("/watchlists/add", data={"category": "unknown"}).status_code == 400
    assert client.get("/watchlists/info_gap/002648/remove").status_code == 405
    response = client.post("/watchlists/add", data={
        "category": "national_champions", "stock_query": "abc", "manual_name": "Test",
    }, follow_redirects=True)
    assert "No match" in response.text


def test_home_navigation(client):
    """Open the default watchlist and follow the link to quarterly stocks."""
    home = client.get("/")
    assert home.status_code == 200
    assert "<h1>Information Gap</h1>" in home.text
    assert 'name="year"' not in home.text
    assert 'href="/gap-stocks">Net Profit Gap Stocks' in home.text
    stocks = client.get("/gap-stocks")
    assert "<h1>Net Profit Gap Stocks</h1>" in stocks.text
    assert 'action="/gap-stocks"' in stocks.text
    assert "卫星化学" in stocks.text
    assert 'href="/">← My Watchlists' in stocks.text


def test_home_ignores_stock_filters(client):
    """Keep the default watchlist visible even with quarterly filters."""
    home = client.get("/?year=2026&quarter=0630&sort=asc")
    assert home.status_code == 200
    assert "<h1>Information Gap</h1>" in home.text


def test_category_navigation(client):
    """Each category keeps the same homepage navigation."""
    home = client.get("/")
    for category in ("info_gap", "resources", "national_champions", "recent_ipos"):
        url = f"/watchlists/{category}"
        assert f'href="{url}"' in home.text
        page = client.get(url)
        assert f'href="{url}" aria-current="page"' in page.text
        assert 'href="/gap-stocks"' in page.text


def test_watchlist_info(client):
    """A saved company links to all six sections and back to its own category."""
    page = client.post("/watchlists/add", data={
        "category": "resources", "stock_query": "002648",
    }, follow_redirects=True)
    url = "/watchlists/resources/002648/info"
    assert "<th>Information</th>" in page.text
    assert ">link</a>" in page.text
    assert f'href="{url}"' in page.text
    assert "No match" not in page.text
    details = client.get(url)
    assert "<h1>卫星化学</h1>" in details.text
    assert "<h2>Company Info</h2>" in details.text
    assert 'href="/watchlists/resources"' in details.text

    for key, label in CompanyService.SECTIONS.items():
        link = f"{url}?section={key}"
        assert f'href="{link}"' in details.text
        section = client.get(link)
        assert section.status_code == 200
        if key == "info":
            assert "Company data is unavailable" in section.text
            assert "Coming soon" not in section.text
        elif key == "broker":
            assert "<h2>Market Links</h2>" in section.text
            assert "Coming soon" not in section.text
        elif key == "research":
            assert "Research reports are unavailable" in section.text
            assert "Coming soon" not in section.text
        elif key == "annual_reports":
            assert "Annual reports are unavailable" in section.text
            assert "Coming soon" not in section.text
        elif key == "shareholders":
            assert "Shareholder data is unavailable" in section.text
            assert "Coming soon" not in section.text
        else:
            assert f"<h2>{label}</h2>" in section.text
            assert "No notes yet" in section.text


def test_missing_stock_keeps_existing_rows(client):
    """A failed lookup keeps saved companies visible in their original category."""
    client.post("/watchlists/add", data={"category": "resources", "stock_query": "002648"})
    page = client.post("/watchlists/add", data={
        "category": "resources", "stock_query": "111111", "manual_name": "Example",
    }, follow_redirects=True)
    assert "No match" in page.text
    assert "<td>002648</td>" in page.text
    assert "<td>111111</td>" not in page.text
    assert client.get("/watchlists/info_gap/002648/info").status_code == 404
    assert client.get("/watchlists/resources/002648/info?section=unknown").status_code == 404


def test_market_links(client):
    """Show all three market links for the selected company in new tabs."""
    client.post("/watchlists/add", data={"category": "resources", "stock_query": "002648"})
    page = client.get("/watchlists/resources/002648/info?section=broker")
    assert page.text.count('href="https://www.tradingview.com/') == 1
    assert ">TradingView ↗</a>" in page.text
    for url in (
        "https://stockpage.10jqka.com.cn/002648/",
        "https://xueqiu.com/S/SZ002648",
        "https://www.tradingview.com/chart/?symbol=002648",
    ):
        assert f'href="{url}" target="_blank" rel="noopener noreferrer"' in page.text
    assert 'href="/watchlists/resources"' in page.text


def test_add_external_match(client, monkeypatch):
    """Save a client result through the same form as a local match."""
    def fake_lookup(self, query):
        return query, "Example"

    monkeypatch.setattr(AKShareClient, "find_stock", fake_lookup)
    page = client.post("/watchlists/add", data={
        "category": "resources", "stock_query": "000123",
    }, follow_redirects=True)
    assert "<td>000123</td>" in page.text
    assert "Example" in page.text
    assert "No match" not in page.text


def test_company_info_fields(client, monkeypatch):
    """Use THS for the first three values and CNInfo only for the addresses."""
    client.post("/watchlists/add", data={"category": "resources", "stock_query": "002648"})
    business = {"主营业务": "A", "产品名称": "B", "经营范围": "C"}
    profile = {"主营业务": "wrong", "注册地址": "D", "办公地址": "E"}
    monkeypatch.setattr(AKShareClient, "get_business", lambda self, code: business)
    monkeypatch.setattr(AKShareClient, "get_profile", lambda self, code: profile)
    page = client.get("/watchlists/resources/002648/info")
    assert page.status_code == 200
    assert "<time " in page.text
    assert "wrong" not in page.text
    assert [line.strip() for line in page.text.splitlines() if "<dd>" in line] == [
        f"<dd>{value}</dd>" for value in "ABCDE"
    ]


def test_company_cache_and_refresh(client, monkeypatch):
    """Reuse saved data across categories until Refresh is submitted."""
    for category in ("resources", "info_gap"):
        client.post("/watchlists/add", data={"category": category, "stock_query": "002648"})

    business = Mock(return_value={"主营业务": "Original", "产品名称": "Products", "经营范围": "Scope"})
    profile = Mock(return_value={"注册地址": "Registered", "办公地址": "Office"})
    monkeypatch.setattr(AKShareClient, "get_business", business)
    monkeypatch.setattr(AKShareClient, "get_profile", profile)
    url = "/watchlists/resources/002648/info"

    first = client.get(url)
    assert f'action="{url}/refresh"' in first.text
    assert "Original" in first.text
    business.return_value = {"主营业务": "Updated"}
    profile.return_value = None
    assert "Original" in client.get(url).text
    assert "Original" in app.test_client().get("/watchlists/info_gap/002648/info").text
    business.assert_called_once_with("002648")
    profile.assert_called_once_with("002648")

    page = client.post(url + "/refresh", follow_redirects=True)
    assert "Updated" in page.text and "Original" not in page.text
    assert "Products" in page.text and "Office" in page.text
    assert "Some fields could not be updated" in page.text
    assert business.call_count == profile.call_count == 2

    business.return_value = {}
    failed = client.post(url + "/refresh", follow_redirects=True)
    assert "Refresh failed" in failed.text
    assert "Updated" in failed.text and "Office" in failed.text
    assert business.call_count == profile.call_count == 3


def test_failed_first_load_retries_only_once_per_request(client, monkeypatch):
    """Do not cache an empty response or double-fetch after a failed refresh."""
    client.post("/watchlists/add", data={"category": "resources", "stock_query": "002648"})
    url = "/watchlists/resources/002648/info"
    business = Mock(return_value=None)
    monkeypatch.setattr(AKShareClient, "get_business", business)
    assert client.get(url + "/refresh").status_code == 405
    assert client.post("/watchlists/info_gap/002648/info/refresh").status_code == 404
    assert "Company data is unavailable" in client.get(url).text
    assert "Company data is unavailable" in client.post(url + "/refresh", follow_redirects=True).text
    assert business.call_count == 2
    business.return_value = {"主营业务": "Recovered"}
    assert "Recovered" in client.get(url).text
    assert "Recovered" in client.get(url).text
    assert business.call_count == 3


def test_market_links_need_no_refresh(client):
    """Market links are generated locally and cannot be refreshed by POST."""
    client.post("/watchlists/add", data={"category": "resources", "stock_query": "002648"})
    base = "/watchlists/resources/002648"
    assert "/refresh" not in client.get(f"{base}/info?section=broker").text
    assert client.post(f"{base}/broker/refresh").status_code == 404


def test_refresh_excludes_notes_and_unknown_sections(client):
    """Keep user notes and unknown sections out of the refresh flow."""
    client.post("/watchlists/add", data={"category": "resources", "stock_query": "002648"})
    base = "/watchlists/resources/002648"
    assert "/refresh" not in client.get(f"{base}/info?section=notes").text
    assert client.post(f"{base}/notes/refresh").status_code == 404
    assert client.post(f"{base}/unknown/refresh").status_code == 404


def test_custom_watchlist(client):
    """Create a category, add from Gap Stocks and return from company information."""
    assert 'action="/watchlists/info_gap/new"' in client.get("/").text
    created = client.post("/watchlists/info_gap/new", data={"name": "  科技 / AI  "})
    url = created.location
    category = url.split("/")[-1]
    assert "<h1>科技 / AI</h1>" in app.test_client().get(url).text
    assert f'<option value="{category}">科技 / AI</option>' in client.get("/gap-stocks").text

    added = client.post("/watchlists/add", data={"category": category, "stock_query": "002648"})
    assert added.location == url
    assert "卫星化学" in client.get(url).text
    assert f'href="{url}">← Back to 科技 / AI' in client.get(url + "/002648/info").text
    assert client.post(url + "/002648/info/refresh").status_code == 302
    client.post(url + "/002648/remove")
    assert "No companies" in client.get(url).text


@pytest.mark.parametrize("name", ["   ", " resource companies ", " tech "])
def test_invalid_category_name(client, name):
    """Reject blank and duplicate names while keeping the current list visible."""
    client.post("/watchlists/resources/new", data={"name": "Tech"})
    response = client.post("/watchlists/resources/new", data={"name": name})
    assert response.status_code == 400
    assert 'role="alert"' in response.text
    assert "<h1>Resource Companies</h1>" in response.text
    assert client.get("/").text.count('href="/watchlists/custom_') == 1


def test_delete_watchlist(client):
    """Require confirmation and remove only the selected list and its memberships."""
    for category in ("info_gap", "resources"):
        client.post("/watchlists/add", data={"category": category, "stock_query": "002648"})
    url = "/watchlists/info_gap/delete"
    assert 'action="/watchlists/info_gap/delete"' in client.get("/").text
    assert client.get(url).status_code == 405
    assert client.post(url).status_code == 400
    assert "002648" in client.get("/").text
    page = client.post(url, data={"confirm": "yes"}, follow_redirects=True)
    assert "<h1>Resource Companies</h1>" in page.text
    assert "002648" in page.text
    assert client.get("/watchlists/info_gap").status_code == 404
    assert client.post(url, data={"confirm": "yes"}).status_code == 404
    assert "Information Gap" not in client.get("/gap-stocks").text


def test_delete_all_and_create_again(client):
    """Keep the homepage and quarterly list usable after deleting the last list."""
    created = client.post("/watchlists/resources/new", data={"name": "科技"})
    for url in ("/watchlists/info_gap", "/watchlists/resources",
                "/watchlists/national_champions", "/watchlists/recent_ipos", created.location):
        assert client.post(url + "/delete", data={"confirm": "yes"}).status_code == 302
    home = app.test_client().get("/").text
    assert 'action="/watchlists/new"' in home
    assert "Delete watchlist" not in home
    assert "Add stock" not in home
    gap = client.get("/gap-stocks").text
    assert "卫星化学" in gap and "Create a watchlist" in gap
    assert "<dialog" not in gap
    new = client.post("/watchlists/new", data={"name": "Information Gap"}, follow_redirects=True)
    assert "<h1>Information Gap</h1>" in new.text
    assert "Resource Companies" not in new.text
