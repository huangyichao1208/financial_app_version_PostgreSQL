from unittest.mock import Mock

from akshare_client import AKShareClient
from financial_app_server import FinancialAppServer


def test_server_isolation(database_factory):
    """A watchlist created on one server stays out of the other server's database."""
    first = FinancialAppServer()
    second = FinancialAppServer()
    first.app.config["DATABASE"] = database_factory()
    second.app.config["DATABASE"] = database_factory()

    client = first.app.test_client()
    client.post("/watchlists/new", data={"name": "First server only"})
    assert "First server only" in client.get("/").text
    assert "First server only" not in second.app.test_client().get("/").text


def test_shared_client(tmp_path, database_url):
    """Use the same injected client for stock lookup and company information."""
    api = Mock(spec=AKShareClient)
    api.find_stock.return_value = ("000123", "Example")
    api.get_business.return_value = {"主营业务": "Sample business"}
    api.get_profile.return_value = {}
    server = FinancialAppServer(client=api)
    server.app.config["DATABASE"] = database_url
    server.app.config["STOCK_FILE"] = tmp_path / "gapstock_20260630.json"
    client = server.app.test_client()

    client.post("/watchlists/add", data={"category": "resources", "stock_query": "000123"})
    page = client.get("/watchlists/resources/000123/info")
    assert "Sample business" in page.text
    api.find_stock.assert_called_once_with("000123")
    api.get_business.assert_called_once_with("000123")
    api.get_profile.assert_called_once_with("000123")
