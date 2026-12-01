"""Calendrier des événements de marché, construit uniquement à partir de sources automatiques :

- Forex Factory (flux JSON) : statistiques macro de la semaine en cours, toutes devises.
- Fed (page FOMC) : réunions de politique monétaire, publiées ~1 an à l'avance.
- BCE (calendrier du Conseil des gouverneurs) : réunions, publiées ~2 ans à l'avance.

Chaque fonction `parse_*` est pure (texte en entrée → événements) pour être testable sans réseau.
"""

import re
import time
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

FF_URL  = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
ECB_URL = "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html"

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; Chrysus/1.0)"}
_TIMEOUT = 15

# Heures habituelles d'annonce des décisions (stables depuis des années)
FED_DECISION_TIME = (14, 0, ZoneInfo("America/New_York"))
ECB_DECISION_TIME = (14, 15, ZoneInfo("Europe/Berlin"))

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

_CENTRAL_BANK_PATTERN = re.compile(
    r"\b(FOMC|ECB|BOE|BOJ|SNB|RBA|RBNZ|BOC|PBOC|Monetary Policy|MPC|"
    r"(Funds|Cash|Bank|Policy|Refinancing|Overnight|Deposit|Loan Prime) Rate)\b",
    re.IGNORECASE,
)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _event(*, source: str, dt: datetime, title: str, country: str, category: str, impact: str,
           all_day: bool = False, forecast: str | None = None, previous: str | None = None) -> dict:
    return {
        "id":       f"{source}-{_slug(country)}-{dt.astimezone(UTC):%Y%m%dT%H%M}-{_slug(title)}",
        "datetime": _iso_utc(dt),
        "all_day":  all_day,
        "title":    title,
        "country":  country,
        "category": category,
        "impact":   impact,
        "forecast": forecast or None,
        "previous": previous or None,
        "source":   source,
    }


# ── Forex Factory ─────────────────────────────────────────────────────────────

def classify_ff(title: str) -> str:
    if "speaks" in title.lower():
        return "speech"
    if _CENTRAL_BANK_PATTERN.search(title):
        return "central_bank"
    return "macro"


def parse_forexfactory(items: list[dict]) -> list[dict]:
    events = []
    for item in items:
        try:
            dt = datetime.fromisoformat(item["date"])
        except (KeyError, ValueError):
            continue
        impact = (item.get("impact") or "").lower()
        title  = item.get("title", "").strip()
        events.append(_event(
            source="forexfactory", dt=dt, title=title,
            country=item.get("country", ""),
            category="holiday" if impact == "holiday" else classify_ff(title),
            impact=impact if impact in {"high", "medium", "low"} else "low",
            all_day=impact == "holiday",
            forecast=item.get("forecast"), previous=item.get("previous"),
        ))
    return events


# ── Fed ───────────────────────────────────────────────────────────────────────

def parse_fed(html: str) -> list[dict]:
    """Réunions programmées du FOMC. La décision tombe le dernier jour de la réunion.
    Un astérisque signale la publication des projections économiques (SEP)."""
    soup   = BeautifulSoup(html, "html.parser")
    events = []
    hour, minute, tz = FED_DECISION_TIME
    for panel in soup.select("div.panel"):
        heading = panel.select_one(".panel-heading")
        year_match = re.search(r"(\d{4}) FOMC Meetings", heading.get_text() if heading else "")
        if not year_match:
            continue
        year = int(year_match.group(1))
        for row in panel.select(".fomc-meeting"):
            month_el, date_el = row.select_one(".fomc-meeting__month"), row.select_one(".fomc-meeting__date")
            if not month_el or not date_el:
                continue
            month_txt, date_txt = month_el.get_text(strip=True), date_el.get_text(strip=True)
            if "(" in date_txt:  # « notation vote », « unscheduled », etc.
                continue
            last_month = _MONTHS.get(month_txt.split("/")[-1].strip()[:3].lower())
            day_match  = re.search(r"(\d+)\*?$", date_txt)
            if not last_month or not day_match:
                continue
            # Réunion de décembre à cheval sur janvier : le dernier jour tombe l'année suivante
            first_month = _MONTHS.get(month_txt.split("/")[0].strip()[:3].lower(), last_month)
            dt = datetime(year + (last_month < first_month), last_month, int(day_match.group(1)),
                          hour, minute, tzinfo=tz)
            sep = "*" in date_txt
            events.append(_event(
                source="fed", dt=dt, country="USD", category="central_bank", impact="high",
                title="Fed : décision de taux (FOMC)" + (" + projections économiques" if sep else ""),
            ))
    return events


# ── BCE ───────────────────────────────────────────────────────────────────────

def parse_ecb(html: str) -> list[dict]:
    """Réunions de politique monétaire du Conseil des gouverneurs (jour de la décision uniquement)."""
    soup   = BeautifulSoup(html, "html.parser")
    events = []
    hour, minute, tz = ECB_DECISION_TIME
    for dt_el in soup.select("dl dt"):
        dd = dt_el.find_next_sibling("dd")
        if not dd:
            continue
        label = dd.get_text(" ", strip=True)
        lower = label.lower()
        if "monetary policy meeting" not in lower or "non-monetary" in lower or "(day 1)" in lower:
            continue
        try:
            day = datetime.strptime(dt_el.get_text(strip=True), "%d/%m/%Y")
        except ValueError:
            continue
        dt = day.replace(hour=hour, minute=minute, tzinfo=tz)
        press = "press conference" in lower
        events.append(_event(
            source="ecb", dt=dt, country="EUR", category="central_bank", impact="high",
            title="BCE : décision de politique monétaire" + (" + conférence de presse" if press else ""),
        ))
    return events


# ── Agrégation ────────────────────────────────────────────────────────────────

CALENDAR_TTL = 3600

SOURCES = {
    "forexfactory": {"url": FF_URL,  "parse": lambda r: parse_forexfactory(r.json())},
    "fed":          {"url": FED_URL, "parse": lambda r: parse_fed(r.text)},
    "ecb":          {"url": ECB_URL, "parse": lambda r: parse_ecb(r.text)},
}

_cache: dict[str, dict] = {}

# Après un échec (Forex Factory limite fortement le débit : HTTP 429), on attend avant de réessayer
RETRY_AFTER = 600


def _load(name: str) -> dict:
    """Renvoie {events, ok, ts, checked}. En cas d'échec, conserve les dernières données valides."""
    src, entry, now = SOURCES[name], _cache.get(name), time.time()
    if entry:
        if entry["ok"] and now - entry["ts"] < CALENDAR_TTL:
            return entry
        if not entry["ok"] and now - entry["checked"] < RETRY_AFTER:
            return entry
    try:
        r = requests.get(src["url"], headers=_HEADERS, timeout=_TIMEOUT)
        r.raise_for_status()
        entry = {"events": src["parse"](r), "ok": True, "ts": now, "checked": now}
    except Exception:  # source indisponible : on sert le cache périmé s'il existe
        entry = {"events": entry["events"] if entry else [], "ok": False,
                 "ts": entry["ts"] if entry else 0.0, "checked": now}
    _cache[name] = entry
    return entry


def merge_events(ff: list[dict], central_banks: list[dict]) -> list[dict]:
    """Forex Factory donne l'heure exacte des décisions de la semaine : on retire alors le doublon scrapé."""
    ff_cb_days = {(e["country"], e["datetime"][:10]) for e in ff if e["category"] == "central_bank"}
    kept   = [e for e in central_banks if (e["country"], e["datetime"][:10]) not in ff_cb_days]
    events = sorted(ff + kept, key=lambda e: e["datetime"])
    # Garantit des id uniques même si une source publie deux fois le même événement
    seen: dict[str, int] = {}
    for e in events:
        n = seen.get(e["id"], 0)
        seen[e["id"]] = n + 1
        if n:
            e["id"] = f"{e['id']}-{n + 1}"
    return events


def get_calendar(start: date, end: date) -> dict:
    loaded = {name: _load(name) for name in SOURCES}
    ff     = loaded["forexfactory"]["events"]
    events = merge_events(ff, loaded["fed"]["events"] + loaded["ecb"]["events"])

    start_s, end_s = start.isoformat(), (end + timedelta(days=1)).isoformat()
    events = [e for e in events if start_s <= e["datetime"][:10] < end_s]

    ff_days = sorted(e["datetime"][:10] for e in ff)
    return {
        "events": events,
        "sources": {
            name: {
                "ok":         entry["ok"],
                "fetched_at": _iso_utc(datetime.fromtimestamp(entry["ts"], UTC)) if entry["ts"] else None,
            }
            for name, entry in loaded.items()
        },
        "macro_coverage": {"start": ff_days[0], "end": ff_days[-1]} if ff_days else None,
    }
