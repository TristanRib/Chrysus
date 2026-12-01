import pandas as pd
import pytest

import llm
import markets
from http_cache import CACHE_MARKET


@pytest.mark.parametrize(
    "path, ticker",
    [
        ("/commodities/gold", "GC=F"),
        ("/forex/eurusd", "EURUSD=X"),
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
    r = client.get("/forex/eurbtc")
    assert r.status_code == 404
    assert "eurbtc" in r.json()["detail"]


def test_invalid_period_returns_400(client):
    assert client.get("/forex/eurusd", params={"period": "10y"}).status_code == 400


def test_empty_history_returns_502(client, monkeypatch):
    class EmptyTicker:
        def __init__(self, _):
            pass

        def history(self, period):
            return pd.DataFrame({"Close": []})

    monkeypatch.setattr(markets.yf, "Ticker", EmptyTicker)
    assert client.get("/commodities/gold").status_code == 502


@pytest.mark.parametrize("period", ["1d", "5d", "1y"])
def test_history_cache_headers(client, period):
    r = client.get("/commodities/gold", params={"period": period})
    assert r.headers["vercel-cdn-cache-control"].startswith(f"max-age={CACHE_MARKET},")
    assert r.headers["cache-control"] == "public, max-age=0, must-revalidate"
    assert r.headers["vary"] == "Origin"


def test_errors_are_not_cached(client):
    assert "vercel-cdn-cache-control" not in client.get("/crypto/bitcoin").headers
    assert "vercel-cdn-cache-control" not in client.get("/forex/eurusd", params={"period": "10y"}).headers


# ── Instantané ────────────────────────────────────────────────────────────────

def test_snapshot_covers_every_asset(client):
    r = client.get("/snapshot")
    assert r.status_code == 200
    items = r.json()
    assert len(items) == sum(len(a) for a in markets.REGISTRY.values())
    gold = next(i for i in items if i["asset"] == "gold")
    assert gold["price"] == 104.123
    assert gold["change_pct"] == round((104.123 - 103.0) / 103.0 * 100, 2)


def test_snapshot_is_cached(client, monkeypatch):
    calls = []
    real = markets._fetch_asset_snapshot
    monkeypatch.setattr(markets, "_fetch_asset_snapshot", lambda *a: calls.append(a) or real(*a))
    first = client.get("/snapshot")
    assert first.headers["vercel-cdn-cache-control"].startswith(f"max-age={CACHE_MARKET},")
    client.get("/snapshot")
    assert len(calls) == sum(len(a) for a in markets.REGISTRY.values())  # 2e appel servi par le cache


def test_snapshot_failure_is_not_cached(client, monkeypatch):
    monkeypatch.setattr(markets, "_fetch_asset_snapshot", lambda *a: None)
    r = client.get("/snapshot")
    assert r.json() == []
    assert "vercel-cdn-cache-control" not in r.headers
    assert markets._snapshot_cache["data"] is None


# ── Analyse IA ────────────────────────────────────────────────────────────────

def test_commentary_without_groq_key_returns_503(client, groq):
    groq(None)
    assert client.get("/commentary/commodities/gold").status_code == 503


def test_commentary(client, groq):
    seen = {}
    groq(lambda **kwargs: seen.update(kwargs) or "  L'or recule.  ")
    r = client.get("/commentary/commodities/gold", params={"period": "5d"})
    assert r.status_code == 200
    assert r.json() == {"commentary": "L'or recule.", "asset": "gold", "period": "5d"}
    assert seen["model"] == llm.COMMENTARY_MODEL


def test_groq_errors_keep_their_status(client, groq):
    class RateLimitError(Exception):
        status_code = 429

    def create(**kwargs):
        raise RateLimitError()

    groq(create)
    r = client.get("/commentary/commodities/gold")
    assert r.status_code == 429
    assert r.json()["detail"] == "Groq error: RateLimitError"
    assert client.get("/calendar/explain", params={"title": "CPI", "country": "USD"}).status_code == 429
