from datetime import date, datetime, timezone
from unittest.mock import Mock

import pandas as pd
import pytest

from akshare_client import AKShareClient
from collect_sentiment import collect
from financial_app_server import FinancialAppServer
from market_repository import MarketRepository
from market_sentiment_service import MarketSentimentService


DAY = date(2026, 6, 12)


@pytest.fixture
def service(database_url, monkeypatch):
    """Use a fixed Friday and separate market database for each test."""
    monkeypatch.setattr(MarketSentimentService, "target_date", staticmethod(lambda: DAY))
    api = Mock(spec=AKShareClient)
    api.get_market_amounts.return_value = (
        pd.DataFrame({"单日情况": ["成交金额", "成交量"], "股票": ["1,200", "90"]}),
        pd.DataFrame({"证券类别": ["股票", "基金"], "成交金额": ["300,000,000", "50"]}),
    )
    api.get_limit_up_pools.return_value = (
        pd.DataFrame({"代码": ["000001", "600030", "300014"]}),
        pd.DataFrame({"代码": ["002648"]}),
    )
    return MarketSentimentService(api, MarketRepository(database_url))


@pytest.fixture
def client(service):
    """Use the same paths and API client for web and collector tests."""
    server = FinancialAppServer(client=service.client)
    server.app.config.update(TESTING=True, DATABASE=service.repository.database_url)
    return server.app.test_client()


def test_shanghai_cutoff():
    """At 10 AM Vancouver time the previous China date matches the Vancouver date."""
    for month, hour in [(1, 18), (7, 17)]:
        now = datetime(2026, month, 12, hour, tzinfo=timezone.utc)
        assert MarketSentimentService.target_date(now) == date(2026, month, 12)


def test_navigation(client, service):
    """Open both histories without calling AKShare."""
    home = client.get("/").text
    assert home.index("Net Profit Gap Stocks") < home.index('href="/sentiment"')
    page = client.get("/sentiment").text
    for key in service.INDICATORS:
        assert f'href="/sentiment/{key}"' in page
        assert "No saved history" in client.get(f"/sentiment/{key}").text
    assert not service.client.mock_calls
    assert client.get("/sentiment/other").status_code == 404


def test_turnover_refresh(client, service):
    """Convert Shanghai units, exclude funds and overwrite only the selected date."""
    action = "/sentiment/amount/refresh"
    for day in ("2026-06-11", "2026-06-12", "2026-06-12"):
        page = client.post(action, data={"date": day}, follow_redirects=True)
        assert "Saved successfully" in page.text
    rows = service.history("amount")
    assert [r["date"] for r in rows] == ["2026-06-12", "2026-06-11"]
    assert rows[0]["total_amount"] == 120_300_000_000
    assert "1,203.00" in page.text and "Last 2 saved days" in page.text
    service.client.get_limit_up_pools.assert_not_called()


def test_break_rate_refresh(client, service):
    """Show the percentage and keep both pool counts."""
    page = client.post("/sentiment/break-rate/refresh", data={"date": DAY.isoformat()},
                       follow_redirects=True)
    assert "25.00%" in page.text
    assert dict(service.history("break-rate")[0]) == {
        "date": DAY.isoformat(), "zt_count": 3, "zb_count": 1, "break_rate": 0.25,
    }
    service.client.get_market_amounts.assert_not_called()


@pytest.mark.parametrize("bad_codes", [[], [None], [""], ["000001"], ["123456", "123456"]])
def test_bad_pools_keep_history(service, bad_codes):
    """Empty, missing, overlapping or duplicate stock codes cannot replace a valid day."""
    service.refresh("break-rate", DAY)
    closed, _ = service.client.get_limit_up_pools.return_value
    service.client.get_limit_up_pools.return_value = closed, pd.DataFrame({"代码": bad_codes})
    assert service.refresh("break-rate", DAY) != "updated"
    assert service.history("break-rate")[0]["break_rate"] == 0.25


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf")])
def test_bad_amount_keeps_history(service, bad):
    """Incomplete or invalid stock totals cannot replace a good result."""
    service.refresh("amount", DAY)
    sh, sz = service.client.get_market_amounts.return_value
    sz["成交金额"] = [bad, 1]
    assert service.refresh("amount", DAY) != "updated"
    assert service.history("amount")[0]["total_amount"] == 120_300_000_000


def test_dates(client, service):
    """Reject invalid or future dates and skip weekends."""
    url = "/sentiment/amount/refresh"
    assert client.get(url).status_code == 405
    for day in ("bad", "2026-06-15"):
        assert client.post(url, data={"date": day}).status_code == 400
    page = client.post(url, data={"date": "2026-06-07"}, follow_redirects=True)
    assert "closed on weekends" in page.text
    assert not service.client.mock_calls


def test_independent_collection(service, client):
    """Continue after one provider fails and backfill only missing weekdays."""
    service.client.get_market_amounts.side_effect = TimeoutError()
    assert collect(service, DAY) == 1
    assert "25.00%" in client.get("/sentiment/break-rate").text
    service.client.get_market_amounts.side_effect = None
    assert collect(service) == 0
    assert len(service.history("amount")) == len(service.history("break-rate")) == 10
    service.client.reset_mock()
    assert collect(service) == 0
    assert not service.client.mock_calls


def test_szse_https_retry(monkeypatch):
    """Read the same Shenzhen workbook over HTTPS after an HTTP failure."""
    from io import BytesIO

    workbook = BytesIO()
    pd.DataFrame({"证券类别": ["股票"], "成交金额(元)": ["1,000"]}).to_excel(workbook, index=False)
    retry = Mock(return_value=BytesIO(workbook.getvalue()))
    monkeypatch.setattr("akshare_client.urlopen", retry)
    monkeypatch.setattr("akshare_client.ak.stock_deal_daily_sse", Mock(return_value=pd.DataFrame()))
    monkeypatch.setattr("akshare_client.ak.stock_summary_szse", Mock(side_effect=ConnectionError()))
    _, sz = AKShareClient().get_market_amounts(DAY)
    assert "txtQueryDate=2026-06-12" in retry.call_args.args[0]
    assert sz["成交金额"].iloc[0] == "1,000"


def test_retry_inconsistent_pools(service):
    """Retry a duplicate response and save only the verified counts."""
    fetch = service.client.get_limit_up_pools
    closed, broken = fetch.return_value
    fetch.side_effect = [(closed, pd.concat([broken, broken])), (closed, broken)]
    assert service.refresh("break-rate", DAY) == "updated"
    assert fetch.call_count == 2
    assert service.history("break-rate")[0]["break_rate"] == 0.25


def test_include_today_after_cutoff():
    """Include the Shanghai date only from 16:00 local time."""
    before = datetime(2026, 6, 12, 7, 59, tzinfo=timezone.utc)
    assert MarketSentimentService.target_date(before) == date(2026, 6, 11)
    assert MarketSentimentService.target_date(before.replace(hour=8, minute=0)) == DAY


@pytest.mark.parametrize("indicator", ["amount", "break-rate"])
def test_fill_past_long_holiday(indicator, service, client, monkeypatch):
    """Keep checking earlier days when the latest weekdays have no data."""
    monkeypatch.setattr(MarketSentimentService, "target_date", staticmethod(lambda: date(2026, 6, 15)))
    fetch = (service.client.get_market_amounts if indicator == "amount"
             else service.client.get_limit_up_pools)
    valid = fetch.return_value
    fetch.side_effect = lambda day: valid if day.day == 2 else (pd.DataFrame(), pd.DataFrame())
    page = client.post(f"/sentiment/{indicator}/refresh", data={"action": "fill"},
                       follow_redirects=True)
    assert "Checked the last 14 calendar days" in page.text
    assert [call.args[0].day for call in fetch.call_args_list] == [15, 12, 11, 10, 9, 8, 5, 4, 3, 2]
    assert [row["date"] for row in service.history(indicator)] == ["2026-06-02"]
