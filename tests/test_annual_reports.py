from datetime import date
from unittest.mock import Mock

import pandas as pd
import pytest

from financial_app_server import FinancialAppServer


@pytest.fixture
def server(database_url):
    """Save the same company in two watchlists in an isolated database."""
    server = FinancialAppServer()
    server.app.config.update(TESTING=True, DATABASE=database_url)
    for category in ("resources", "info_gap"):
        server.get_watchlist_repository().save_stock(category, "300014", "亿纬锂能")
    return server


def test_annual_reports(server, monkeypatch):
    """Show the newest filings first and share one saved list across watchlists."""
    url = "https://www.cninfo.com.cn/new/disclosure/detail?announcementId=123"
    lookup = Mock(return_value=pd.DataFrame([
        {"代码": "300014", "公告标题": "2024年年度报告", "公告时间": "2025-03-20"},
        {"代码": "300014", "公告标题": "2025年年度报告", "公告时间": "2026-03-28", "公告链接": url},
        {"代码": "300014", "公告标题": "2025年年度报告摘要", "公告时间": "2026-03-28"},
        {"代码": "600030", "公告标题": "Other company"},
    ]))
    monkeypatch.setattr("akshare_client.ak.stock_zh_a_disclosure_report_cninfo", lookup)
    client = server.app.test_client()
    path = "/watchlists/resources/300014/info?section=annual_reports"
    page = client.get(path).text
    assert "Coming soon" not in page and "Other company" not in page
    assert page.index("2025年年度报告") < page.index("2024年年度报告")
    assert "2025年年度报告摘要" in page and "2026-03-28" in page
    assert f'href="{url}" target="_blank"' in page
    assert 'action="/watchlists/resources/300014/annual_reports/refresh"' in page
    assert "2025年年度报告" in client.get(path.replace("resources", "info_gap")).text
    today = date.today()
    lookup.assert_called_once_with(
        symbol="300014", market="沪深京", category="年报",
        start_date=f"{today.year - 5}0101", end_date=today.strftime("%Y%m%d"),
    )


def test_annual_refresh(server, monkeypatch):
    """Update the list on success and keep the saved data and time on failure."""
    lookup = Mock(side_effect=[
        pd.DataFrame([{"公告标题": "First"}]),
        pd.DataFrame([{"公告标题": "Updated", "公告链接": "javascript:void(0)"}]),
        TimeoutError(),
    ])
    monkeypatch.setattr("akshare_client.ak.stock_zh_a_disclosure_report_cninfo", lookup)
    client = server.app.test_client()
    action = "/watchlists/resources/300014/annual_reports/refresh"
    assert "First" in client.get("/watchlists/resources/300014/info?section=annual_reports").text
    page = client.post(action, follow_redirects=True)
    assert page.request.args["section"] == "annual_reports"
    assert "Updated" in page.text and "javascript:" not in page.text
    repository = server.get_company_service().repository
    saved = repository.get_annual_reports("300014")
    failed = client.post(action, follow_redirects=True)
    assert "Refresh failed" in failed.text and "Updated" in failed.text
    assert repository.get_annual_reports("300014") == saved
    assert lookup.call_count == 3


def test_empty_annual_refresh(server, monkeypatch):
    """Avoid caching empty results or fetching twice after a failed POST."""
    lookup = Mock(return_value=pd.DataFrame())
    monkeypatch.setattr("akshare_client.ak.stock_zh_a_disclosure_report_cninfo", lookup)
    page = server.app.test_client().post(
        "/watchlists/resources/300014/annual_reports/refresh", follow_redirects=True
    )
    assert "Annual reports are unavailable" in page.text
    assert server.get_company_service().repository.get_annual_reports("300014") is None
    lookup.assert_called_once()
