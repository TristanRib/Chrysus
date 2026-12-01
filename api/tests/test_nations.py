import nations


class FakeIMF:
    calls: list = []

    def __init__(self, url):
        FakeIMF.calls.append(url)
        self.indicator = url.rsplit("/", 1)[-1]

    def raise_for_status(self):
        if self.indicator == "LUR":
            raise nations.requests.HTTPError("503")

    def json(self):
        return {"values": {self.indicator: {
            "USA": {"2024": 2.8, "2025": None, "2026": 2.1, "2030": 1.9},
            "FRA": {"2023": 1.14},
            "ZZZ": {"2026": 9.9},
        }}}


def test_latest_imf_value_skips_projections_and_nulls():
    assert nations.latest_imf_value({"2024": 2.8, "2025": None, "2031": 1.0}, 2026) == {"value": 2.8, "year": "2024"}
    assert nations.latest_imf_value({}, 2026) is None


def test_nations(client, monkeypatch):
    FakeIMF.calls = []
    monkeypatch.setattr(nations.requests, "get", lambda url, **kw: FakeIMF(url))
    monkeypatch.setattr(nations.time, "strftime", lambda fmt: "2026")
    r = client.get("/nations")
    assert r.status_code == 200
    assert len(FakeIMF.calls) == len(nations.MACRO_INDICATORS)  # un appel par indicateur
    countries = {c["code"]: c for c in r.json()}
    assert list(countries) == [c["code"] for c in nations.MACRO_COUNTRIES]
    assert countries["USA"]["indicators"]["gdp_growth"] == {"value": 2.1, "year": "2026"}
    assert countries["FRA"]["indicators"]["cpi"] == {"value": 1.1, "year": "2023"}
    assert countries["USA"]["indicators"]["unemployment"] is None  # indicateur en erreur
    assert countries["JPN"]["indicators"]["gdp_growth"] is None
    assert r.headers["vercel-cdn-cache-control"].startswith("max-age=86400,")


def test_nations_imf_down_is_not_cached(client, monkeypatch):
    def down(url, **kw):
        raise nations.requests.ConnectionError()

    monkeypatch.setattr(nations.requests, "get", down)
    r = client.get("/nations")
    assert r.status_code == 200
    assert "vercel-cdn-cache-control" not in r.headers
    assert nations._macro_cache["data"] is None
