from datetime import date

from fastapi import Response

import calendar_sources as cs
import events

FED_HTML = """
<div class="panel panel-default">
  <div class="panel-heading"><h4><a id="1">2026 FOMC Meetings</a></h4></div>
  <div class="row fomc-meeting"><div class="fomc-meeting__month"><strong>January</strong></div>
    <div class="fomc-meeting__date">27-28</div></div>
  <div class="row fomc-meeting"><div class="fomc-meeting__month"><strong>March</strong></div>
    <div class="fomc-meeting__date">17-18*</div></div>
  <div class="row fomc-meeting"><div class="fomc-meeting__month"><strong>Apr/May</strong></div>
    <div class="fomc-meeting__date">30-1</div></div>
  <div class="row fomc-meeting"><div class="fomc-meeting__month"><strong>March</strong></div>
    <div class="fomc-meeting__date">22 (notation vote)</div></div>
</div>
<div class="panel panel-default"><div class="panel-heading"><h4>Other panel</h4></div></div>
"""

ECB_HTML = """
<dl>
  <dt> 16/12/2026 </dt><dd>Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 1)<br></dd>
  <dt> 17/12/2026 </dt>
  <dd>Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 2), followed by press conference<br></dd>
  <dt> 24/02/2027 </dt><dd>Governing Council of the ECB: non-monetary policy meeting (virtual)<br></dd>
  <dt> 10/06/2027 </dt><dd>Governing Council of the ECB: monetary policy meeting in Frankfurt<br></dd>
</dl>
"""

FF_ITEMS = [
    {"title": "Non-Farm Employment Change", "country": "USD", "date": "2026-12-04T08:30:00-05:00",
     "impact": "High", "forecast": "150K", "previous": "120K"},
    {"title": "BOJ Gov Ueda Speaks", "country": "JPY", "date": "2026-11-29T20:05:00-05:00",
     "impact": "High", "forecast": "", "previous": ""},
    {"title": "Federal Funds Rate", "country": "USD", "date": "2026-12-09T14:00:00-05:00",
     "impact": "High", "forecast": "3.50%", "previous": "3.75%"},
    {"title": "Bank Holiday", "country": "JPY", "date": "2026-12-01T00:00:00-05:00",
     "impact": "Holiday", "forecast": "", "previous": ""},
    {"title": "Broken", "country": "USD", "date": "not a date", "impact": "Low"},
]


def test_parse_fed():
    events = cs.parse_fed(FED_HTML)
    assert [e["datetime"] for e in events] == [
        "2026-01-28T19:00:00Z",   # 14h New York, heure d'hiver
        "2026-03-18T18:00:00Z",   # heure d'été
        "2026-05-01T18:00:00Z",   # réunion à cheval sur deux mois
    ]
    assert "projections" in events[1]["title"] and "projections" not in events[0]["title"]
    assert all(e["country"] == "USD" and e["category"] == "central_bank" for e in events)


def test_parse_ecb_keeps_only_decision_days():
    events = cs.parse_ecb(ECB_HTML)
    assert [e["datetime"] for e in events] == ["2026-12-17T13:15:00Z", "2027-06-10T12:15:00Z"]
    assert "conférence de presse" in events[0]["title"]
    assert "conférence de presse" not in events[1]["title"]


def test_parse_forexfactory():
    events = {e["title"]: e for e in cs.parse_forexfactory(FF_ITEMS)}
    assert "Broken" not in events
    nfp = events["Non-Farm Employment Change"]
    assert nfp["datetime"] == "2026-12-04T13:30:00Z"
    assert (nfp["category"], nfp["impact"], nfp["forecast"]) == ("macro", "high", "150K")
    assert events["BOJ Gov Ueda Speaks"]["category"] == "speech"
    assert events["BOJ Gov Ueda Speaks"]["forecast"] is None
    assert events["Federal Funds Rate"]["category"] == "central_bank"
    holiday = events["Bank Holiday"]
    assert (holiday["category"], holiday["all_day"], holiday["impact"]) == ("holiday", True, "low")


def test_merge_drops_scraped_duplicate_of_forexfactory_decision():
    ff  = cs.parse_forexfactory(FF_ITEMS)
    fed = cs.parse_fed(FED_HTML.replace("27-28", "8-9").replace("January", "December"))
    merged = cs.merge_events(ff, fed)
    dec_9 = [e for e in merged if e["datetime"].startswith("2026-12-09")]
    assert [e["source"] for e in dec_9] == ["forexfactory"]
    assert merged == sorted(merged, key=lambda e: e["datetime"])


class FakeResponse:
    def __init__(self, url):
        self.url = url
        self.text = FED_HTML if "federalreserve" in url else ECB_HTML

    def raise_for_status(self):
        if "ecb" in self.url and FakeResponse.ecb_down:
            raise cs.requests.HTTPError("503")

    def json(self):
        return FF_ITEMS


def test_calendar_endpoint(client, monkeypatch):
    FakeResponse.ecb_down = False
    monkeypatch.setattr(cs, "_cache", {})
    monkeypatch.setattr(cs.requests, "get", lambda url, **kw: FakeResponse(url))
    r = client.get("/calendar", params={"start": "2026-12-01", "end": "2026-12-31"})
    assert r.status_code == 200
    body = r.json()
    assert {e["source"] for e in body["events"]} == {"forexfactory", "ecb"}
    assert all("2026-12-01" <= e["datetime"][:10] <= "2026-12-31" for e in body["events"])
    assert body["macro_coverage"] == {"start": "2026-11-30", "end": "2026-12-09"}
    assert all(s["ok"] for s in body["sources"].values())
    assert r.headers["vercel-cdn-cache-control"].startswith("max-age=3600,")
    assert r.headers["cache-control"] == "public, max-age=0, must-revalidate"


def test_calendar_survives_a_failing_source(client, monkeypatch):
    FakeResponse.ecb_down = True
    monkeypatch.setattr(cs, "_cache", {})
    monkeypatch.setattr(cs.requests, "get", lambda url, **kw: FakeResponse(url))
    r = client.get("/calendar", params={"start": "2026-01-01", "end": "2026-12-31"})
    body = r.json()
    assert r.headers["vercel-cdn-cache-control"].startswith("max-age=600,")
    assert body["sources"]["ecb"]["ok"] is False
    assert body["sources"]["fed"]["ok"] is True
    assert not any(e["source"] == "ecb" for e in body["events"])


def test_calendar_rejects_bad_range(client):
    r = client.get("/calendar", params={"start": "2026-12-31", "end": "2026-12-01"})
    assert r.status_code == 400
    assert "vercel-cdn-cache-control" not in r.headers  # une erreur ne doit pas être mise en cache
    assert client.get("/calendar", params={"start": "2026-01-01", "end": "2028-01-01"}).status_code == 400


def test_calendar_default_range(monkeypatch):
    seen = {}
    monkeypatch.setattr(events, "get_calendar", lambda s, e: seen.update(start=s, end=e) or {})
    events.get_calendar_events(Response())
    assert (seen["end"] - seen["start"]).days == 90
    assert seen["start"] < date.today()


def test_failed_source_is_not_retried_immediately(monkeypatch):
    calls = []

    def failing_get(url, **kw):
        calls.append(url)
        raise cs.requests.ConnectionError()

    monkeypatch.setattr(cs, "_cache", {})
    monkeypatch.setattr(cs.requests, "get", failing_get)
    cs._load("forexfactory")
    cs._load("forexfactory")
    assert len(calls) == 1

    monkeypatch.setattr(cs.time, "time", lambda: cs._cache["forexfactory"]["checked"] + cs.RETRY_AFTER + 1)
    cs._load("forexfactory")
    assert len(calls) == 2


def test_event_ids_are_unique():
    same_title = [
        {"title": "Unemployment Rate", "country": "CAD", "date": "2026-12-04T08:30:00-05:00", "impact": "High"},
        {"title": "Unemployment Rate", "country": "USD", "date": "2026-12-04T08:30:00-05:00", "impact": "High"},
        {"title": "Unemployment Rate", "country": "USD", "date": "2026-12-04T08:30:00-05:00", "impact": "High"},
    ]
    events = cs.merge_events(cs.parse_forexfactory(same_title + FF_ITEMS), cs.parse_fed(FED_HTML))
    ids = [e["id"] for e in events]
    assert len(ids) == len(set(ids))


def test_calendar_cache_varies_on_origin(client, monkeypatch):
    monkeypatch.setattr(cs, "_load", lambda name: {"events": [], "ok": True, "ts": 1.0, "checked": 1.0})
    for headers in ({}, {"Origin": "http://localhost:3000"}):
        r = client.get("/calendar", headers=headers)
        assert "origin" in r.headers["vary"].lower()
