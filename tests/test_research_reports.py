from datetime import date
from unittest.mock import Mock

import pandas as pd
import pytest

from financial_app_server import FinancialAppServer


@pytest.fixture
def client(database_url):
    """Save one stock in two watchlists using a temporary database."""
    server = FinancialAppServer()
    server.app.config.update(TESTING=True, DATABASE=database_url)
    for category in ("resources", "info_gap"):
        server.get_watchlist_repository().save_stock(category, "920019", "铜冠矿建")
    return server.app.test_client()


def test_research_list(client, monkeypatch):
    """Display newest reports first, keeping valid titles even without PDF links."""
    pdf = "https://pdf.dfcfw.com/pdf/example.pdf"
    lookup = Mock(return_value=pd.DataFrame([
        {"股票代码": "920019", "报告名称": "Older", "日期": date(2024, 9, 16)},
        {"股票代码": "920019", "报告名称": "Newer", "机构": "华金证券",
         "日期": date(2024, 9, 18), "报告PDF链接": pdf},
        {"股票代码": "920019", "报告名称": "Missing link", "报告PDF链接": "javascript:void(0)"},
        {"股票代码": "600030", "报告名称": "Wrong company"},
        {"股票代码": "920019", "报告名称": "  "},
    ]))
    monkeypatch.setattr("akshare_client.ak.stock_research_report_em", lookup)
    path = "/watchlists/resources/920019/info?section=research"
    page = client.get(path).text
    assert "3 research reports" in page and "Wrong company" not in page
    assert page.index("Newer") < page.index("Older")
    assert "2024-09-18" in page and "华金证券" in page
    assert f'href="{pdf}" target="_blank"' in page
    assert "No PDF link" in page and "javascript:" not in page
    assert 'action="/watchlists/resources/920019/research/refresh"' in page
    assert "Newer" in client.get(path.replace("resources", "info_gap")).text
    lookup.assert_called_once_with(symbol="920019")


def test_refresh_research(client, monkeypatch):
    """Merge reports, fill missing links and keep the saved list after a failure."""
    pdf = "https://pdf.dfcfw.com/pdf/report.pdf"
    row = {"报告名称": "Original", "日期": "2024-09-18", "机构": "华金证券"}
    lookup = Mock(side_effect=[
        pd.DataFrame([row, row]),
        pd.DataFrame([{**row, "报告PDF链接": pdf}, {**row, "机构": "Other broker"}]),
        pd.DataFrame([row]),
        TimeoutError(),
    ])
    monkeypatch.setattr("akshare_client.ak.stock_research_report_em", lookup)
    action = "/watchlists/resources/920019/research/refresh"
    first = client.post(action, follow_redirects=True)
    assert first.request.args["section"] == "research"
    assert first.text.count("Original") == 1 and "No PDF link" in first.text
    updated = client.post(action, follow_redirects=True)
    assert pdf in updated.text and "2 research reports" in updated.text
    partial = client.post(action, follow_redirects=True)
    assert pdf in partial.text and "Other broker" in partial.text
    failed = client.post(action, follow_redirects=True)
    assert "Refresh failed" in failed.text and pdf in failed.text
    assert lookup.call_count == 4


def test_empty_research(client, monkeypatch):
    """Skip the redirect retry and let the next normal visit try again."""
    lookup = Mock(return_value=pd.DataFrame())
    monkeypatch.setattr("akshare_client.ak.stock_research_report_em", lookup)
    page = client.post("/watchlists/resources/920019/research/refresh", follow_redirects=True)
    assert "Research reports are unavailable" in page.text
    lookup.assert_called_once_with(symbol="920019")
    client.get("/watchlists/resources/920019/info?section=research")
    assert lookup.call_count == 2
