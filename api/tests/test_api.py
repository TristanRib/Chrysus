import pandas as pd
import pytest

import main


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


def test_commentary(client, monkeypatch):
    from types import SimpleNamespace

    seen = {}

    def create(**kwargs):
        seen.update(kwargs)
        msg = SimpleNamespace(content="  L'or recule.  ")
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(main, "_groq_client", fake)
    r = client.get("/commentary/commodities/gold", params={"period": "5d"})
    assert r.status_code == 200
    assert r.json() == {"commentary": "L'or recule.", "asset": "gold", "period": "5d"}
    assert seen["model"] == main.COMMENTARY_MODEL



@pytest.mark.parametrize("value, expected", [
    (None, "http://localhost:3000"),
    ("", "http://localhost:3000"),
    ("# origine autorisée par CORS", "http://localhost:3000"),
    ("https://chrysus.vercel.app/", "https://chrysus.vercel.app"),
    (" http://localhost:3001 ", "http://localhost:3001"),
])
def test_frontend_origin(value, expected):
    assert main.frontend_origin(value) == expected


@pytest.mark.parametrize("period", ["1d", "5d", "1y"])
def test_history_cache_headers(client, period):
    r = client.get("/commodities/gold", params={"period": period})
    assert r.headers["vercel-cdn-cache-control"].startswith(f"max-age={main.CACHE_MARKET},")
    assert r.headers["cache-control"] == "public, max-age=0, must-revalidate"
    assert r.headers["vary"] == "Origin"


def test_errors_are_not_cached(client):
    assert "vercel-cdn-cache-control" not in client.get("/crypto/bitcoin").headers
    assert "vercel-cdn-cache-control" not in client.get("/forex/eurusd", params={"period": "10y"}).headers


def test_snapshot_is_cached(client, monkeypatch):
    calls = []
    real = main._fetch_asset_snapshot
    monkeypatch.setattr(main, "_fetch_asset_snapshot", lambda *a: calls.append(a) or real(*a))
    first = client.get("/snapshot")
    assert first.headers["vercel-cdn-cache-control"].startswith("max-age=60,")
    client.get("/snapshot")
    assert len(calls) == sum(len(a) for a in main.REGISTRY.values())  # 2e appel servi par le cache


def test_snapshot_failure_is_not_cached(client, monkeypatch):
    monkeypatch.setattr(main, "_fetch_asset_snapshot", lambda *a: None)
    r = client.get("/snapshot")
    assert r.json() == []
    assert "vercel-cdn-cache-control" not in r.headers
    assert main._snapshot_cache["data"] is None


class FakeIMF:
    calls: list = []

    def __init__(self, url):
        FakeIMF.calls.append(url)
        self.indicator = url.rsplit("/", 1)[-1]

    def raise_for_status(self):
        if self.indicator == "LUR":
            raise main.requests.HTTPError("503")

    def json(self):
        return {"values": {self.indicator: {
            "USA": {"2024": 2.8, "2025": None, "2026": 2.1, "2030": 1.9},
            "FRA": {"2023": 1.14},
            "ZZZ": {"2026": 9.9},
        }}}


def test_latest_imf_value_skips_projections_and_nulls():
    assert main.latest_imf_value({"2024": 2.8, "2025": None, "2031": 1.0}, 2026) == {"value": 2.8, "year": "2024"}
    assert main.latest_imf_value({}, 2026) is None


def test_nations(client, monkeypatch):
    FakeIMF.calls = []
    monkeypatch.setattr(main.requests, "get", lambda url, **kw: FakeIMF(url))
    monkeypatch.setattr(main.time, "strftime", lambda fmt: "2026")
    r = client.get("/nations")
    assert r.status_code == 200
    assert len(FakeIMF.calls) == len(main.MACRO_INDICATORS)  # un appel par indicateur
    countries = {c["code"]: c for c in r.json()}
    assert list(countries) == [c["code"] for c in main.MACRO_COUNTRIES]
    assert countries["USA"]["indicators"]["gdp_growth"] == {"value": 2.1, "year": "2026"}
    assert countries["FRA"]["indicators"]["cpi"] == {"value": 1.1, "year": "2023"}
    assert countries["USA"]["indicators"]["unemployment"] is None  # indicateur en erreur
    assert countries["JPN"]["indicators"]["gdp_growth"] is None
    assert r.headers["vercel-cdn-cache-control"].startswith("max-age=86400,")


def test_nations_imf_down_is_not_cached(client, monkeypatch):
    def down(url, **kw):
        raise main.requests.ConnectionError()

    monkeypatch.setattr(main.requests, "get", down)
    r = client.get("/nations")
    assert r.status_code == 200
    assert "vercel-cdn-cache-control" not in r.headers
    assert main._macro_cache["data"] is None
