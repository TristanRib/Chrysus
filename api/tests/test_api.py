import pandas as pd
import pytest

import main


@pytest.mark.parametrize(
    "path, ticker",
    [
        ("/commodities/gold", "GC=F"),
        ("/forex/eurusd", "EURUSD=X"),
        ("/crypto/bitcoin", "BTC-USD"),
    ],
)
def test_history_endpoints(client, path, ticker):
    r = client.get(path, params={"period": "5d"})
    assert r.status_code == 200
    body = r.json()
    assert body["ticker"] == ticker
    assert body["period"] == "5d"
    assert body["data"][0] == {"date": "2026-01-01", "close": 100.0}
    assert body["data"][-1]["close"] == 104.12


def test_asset_lookup_is_case_insensitive(client):
    assert client.get("/commodities/GOLD").status_code == 200


def test_unknown_asset_returns_404(client):
    r = client.get("/crypto/dogecoin")
    assert r.status_code == 404
    assert "dogecoin" in r.json()["detail"]


def test_invalid_period_returns_400(client):
    assert client.get("/forex/eurusd", params={"period": "10y"}).status_code == 400


def test_empty_history_returns_502(client, monkeypatch):
    class EmptyTicker:
        def __init__(self, _):
            pass

        def history(self, period):
            return pd.DataFrame({"Close": []})

    monkeypatch.setattr(main.yf, "Ticker", EmptyTicker)
    assert client.get("/commodities/gold").status_code == 502


def test_snapshot_covers_every_asset(client):
    r = client.get("/snapshot")
    assert r.status_code == 200
    items = r.json()
    assert len(items) == sum(len(a) for a in main.REGISTRY.values())
    gold = next(i for i in items if i["asset"] == "gold")
    assert gold["price"] == 104.123
    assert gold["change_pct"] == round((104.123 - 103.0) / 103.0 * 100, 2)


def test_commentary_without_groq_key_returns_503(client, monkeypatch):
    monkeypatch.setattr(main, "_groq_client", None)
    assert client.get("/commentary/commodities/gold").status_code == 503


def test_commentary_invalid_mode_returns_400(client):
    assert client.get("/commentary/commodities/gold", params={"mode": "long"}).status_code == 400
