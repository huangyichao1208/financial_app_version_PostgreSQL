from unittest.mock import Mock

import pandas as pd
import pytest

from akshare_client import AKShareClient
from company_profile_repository import CompanyProfileRepository
from company_service import CompanyService


def test_cninfo_match_skips_ths(monkeypatch):
    """Stop at the first confirmed CNInfo match."""
    profile = Mock(return_value=pd.DataFrame([{"A股代码": "600030", "A股简称": "中信证券"}]))
    business = Mock()
    monkeypatch.setattr("akshare_client.ak.stock_profile_cninfo", profile)
    monkeypatch.setattr("akshare_client.ak.stock_zyjs_ths", business)
    assert AKShareClient().find_stock("600030") == ("600030", "中信证券")
    profile.assert_called_once_with(symbol="600030")
    business.assert_not_called()


def test_ths_fallback(monkeypatch):
    """Keep the leading zeros when CNInfo is unavailable."""
    profile = Mock(side_effect=TimeoutError())
    business = Mock(return_value=pd.DataFrame([{"股票代码": "000066", "主营业务": "计算产业"}]))
    monkeypatch.setattr("akshare_client.ak.stock_profile_cninfo", profile)
    monkeypatch.setattr("akshare_client.ak.stock_zyjs_ths", business)
    assert AKShareClient().find_stock("000066") == ("000066", "Name unavailable")
    business.assert_called_once_with(symbol="000066")


def test_unconfirmed_stock(monkeypatch):
    """Ignore a different company's profile and a code echoed without business data."""
    profile = pd.DataFrame([{"A股代码": "600030", "A股简称": "中信证券"}])
    business = pd.DataFrame([{"股票代码": "111111", "主营业务": float("nan")}])
    monkeypatch.setattr("akshare_client.ak.stock_profile_cninfo", lambda symbol: profile)
    monkeypatch.setattr("akshare_client.ak.stock_zyjs_ths", lambda symbol: business)
    assert AKShareClient().find_stock("111111") is None


@pytest.mark.parametrize("failed", ["ths", "cninfo"])
def test_partial_company_info(monkeypatch, failed, database_url):
    """One failed provider must not hide the other provider's fields."""
    profile = Mock(return_value=pd.DataFrame([{"A股代码": "000066", "办公地址": "Office"}]))
    business = Mock(return_value=pd.DataFrame([{"股票代码": "000066", "产品名称": "Products"}]))
    if failed == "ths":
        business.side_effect = TimeoutError()
    else:
        profile.side_effect = TimeoutError()
    monkeypatch.setattr("akshare_client.ak.stock_profile_cninfo", profile)
    monkeypatch.setattr("akshare_client.ak.stock_zyjs_ths", business)
    repository = CompanyProfileRepository(database_url)
    fields = CompanyService(AKShareClient(), repository).get_company_info("000066")["fields"]
    assert fields["Product Names"] == (None if failed == "ths" else "Products")
    assert fields["Office Address"] == (None if failed == "cninfo" else "Office")
