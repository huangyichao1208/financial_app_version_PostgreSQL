from datetime import date
from unittest.mock import Mock, call

import pandas as pd
import pytest

from akshare_client import AKShareClient
from company_service import CompanyService
from financial_app_server import FinancialAppServer


@pytest.mark.parametrize("code, symbol", [
    ("600030", "sh600030"), ("002648", "sz002648"), ("920186", "bj920186"),
])
def test_shareholder_request(monkeypatch, code, symbol):
    """Pass the exchange prefix and date, keeping at most ten valid names."""
    rows = [{"股东名称": f"Holder {n}", "变动比率": float("nan")} for n in range(12)]
    lookup = Mock(return_value=pd.DataFrame(rows))
    monkeypatch.setattr("akshare_client.ak.stock_gdfx_top_10_em", lookup)
    result = AKShareClient().get_shareholders(code, "20260930")
    lookup.assert_called_once_with(symbol=symbol, date="20260930")
    assert len(result) == 10
    assert result[0]["变动比率"] is None


def test_completed_quarters():
    """Include quarter end itself and roll back to December before Q1 ends."""
    service = CompanyService(None, None)
    assert service.period_candidates(date(2026, 3, 30))[0] == "20251231"
    periods = service.period_candidates(date(2026, 3, 31))
    assert periods[:3] == ["20260331", "20251231", "20250930"]
    assert periods[-1] == "20210331"


@pytest.fixture
def client(database_url, monkeypatch):
    """Use three known quarters and an isolated database for the same stock in two lists."""
    server = FinancialAppServer()
    server.app.config.update(TESTING=True, DATABASE=database_url)
    for category in ("resources", "info_gap"):
        server.get_watchlist_repository().save_stock(category, "002648", "卫星化学")
    monkeypatch.setattr(CompanyService, "period_candidates",
                        lambda self: ["20260930", "20260630", "20260331"])
    return server.app.test_client()


def test_latest_report_and_refresh(client, monkeypatch):
    """Skip errors and empty reports, share the cache and refresh only on demand."""
    rows = pd.DataFrame([
        {"股东名称": "甲", "持股数": 123456, "占总股本持股比例": 12.3, "增减": "不变"},
        {"股东名称": "乙", "变动比率": -1.25},
        {"股东名称": "丙", "变动比率": 0},
        {"股东名称": "丁", "增减": "新进"},
    ])
    lookup = Mock(side_effect=[TimeoutError(), pd.DataFrame(), rows])
    monkeypatch.setattr("akshare_client.ak.stock_gdfx_top_10_em", lookup)
    url = "/watchlists/resources/002648/info?section=shareholders"
    action = "/watchlists/resources/002648/shareholders/refresh"
    page = client.get(url).text
    assert f'action="{action}"' in page
    assert "2026-03-31" in page and "123,456" in page and "12.30%" in page
    assert "-1.25%" in page and "0.00%" in page and "nan" not in page
    assert "Unchanged" in page and "Decreased" in page and "New" in page
    assert "2026-03-31" in client.get(url.replace("resources", "info_gap")).text
    assert lookup.call_args_list == [
        call(symbol="sz002648", date=period) for period in ("20260930", "20260630", "20260331")
    ]

    lookup.side_effect = [pd.DataFrame([{"股东名称": "Updated", "变动比率": 1.5}])]
    result = client.post(action, follow_redirects=True)
    assert result.request.args["section"] == "shareholders"
    assert "2026-09-30" in result.text and "Increased" in result.text
    assert lookup.call_count == 4

    lookup.side_effect = [pd.DataFrame(), rows]
    failed = client.post(action, follow_redirects=True)
    assert "Refresh failed" in failed.text and "2026-09-30" in failed.text
    assert "Updated" in failed.text and lookup.call_count == 5


def test_no_report(client, monkeypatch):
    """A failed refresh must not start another series of requests on redirect."""
    lookup = Mock(return_value=pd.DataFrame())
    monkeypatch.setattr("akshare_client.ak.stock_gdfx_top_10_em", lookup)
    page = client.post("/watchlists/resources/002648/shareholders/refresh", follow_redirects=True)
    assert "Shareholder data is unavailable" in page.text
    assert lookup.call_count == 3
