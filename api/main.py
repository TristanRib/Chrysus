import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import requests
import yfinance as yf
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from groq import Groq

from calendar_sources import CALENDAR_TTL, RETRY_AFTER, get_calendar
from event_explainer import ExplanationError, explain_event

load_dotenv(Path(__file__).parent.parent / ".env")

app = FastAPI()

_groq_key    = os.environ.get("GROQ_KEY", "")
_groq_client = Groq(api_key=_groq_key) if _groq_key else None

DEFAULT_FRONTEND_URL = "http://localhost:3000"


def frontend_origin(value: str | None) -> str:
    """Origine autorisée par CORS. Une valeur vide ou invalide (ex. un commentaire lu comme valeur
    dans le .env) bloquerait toutes les requêtes du navigateur : on retombe alors sur le défaut."""
    value = (value or "").strip().rstrip("/")
    return value if value.startswith(("http://", "https://")) else DEFAULT_FRONTEND_URL


app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_origin(os.environ.get("FRONTEND_URL"))],
    allow_methods=["GET"],
    allow_headers=["*"],
)

VALID_PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y"}


# ── Cache ─────────────────────────────────────────────────────────────────────
# Quatre durées selon la nature de la donnée, appliquées à l'identique en mémoire et sur le CDN.
CACHE_MARKET           = 60             # prix et historiques
CACHE_CALENDAR         = CALENDAR_TTL   # 1 h (calendar_sources)
CACHE_CALENDAR_PARTIAL = RETRY_AFTER    # 10 min si une source du calendrier a échoué
CACHE_SLOW             = 86400          # données annuelles du FMI
CACHE_FROZEN           = 30 * 86400     # explications d'événements (ne dépendent pas de l'actualité)
CACHE_STALE            = 86400          # durée pendant laquelle le CDN peut servir une réponse périmée


def cdn_cache(response: Response, seconds: int) -> None:
    """Cache partagé sur le CDN Vercel uniquement (toutes instances confondues).

    - stale-while-revalidate : à expiration, le visiteur reçoit l'ancienne réponse pendant le recalcul.
    - stale-if-error : si l'API plante, le CDN continue de servir la dernière réponse valide.
    - Pas de cache navigateur : le CDN répond déjà vite, et un second cache ajouterait son retard
      à celui du CDN sans pouvoir être vidé à distance.
    - Vary: Origin évite de resservir au navigateur une réponse obtenue sans en-tête CORS.
    """
    response.headers["Vercel-CDN-Cache-Control"] = (
        f"max-age={seconds}, stale-while-revalidate={CACHE_STALE}, stale-if-error={CACHE_STALE}"
    )
    response.headers["Cache-Control"] = "public, max-age=0, must-revalidate"
    response.headers["Vary"] = "Origin"

COMMODITIES: dict[str, str] = {
    "gold":   "GC=F",
    "silver": "SI=F",
    "oil":    "CL=F",
    "gas":    "NG=F",
    "copper": "HG=F",
    "wheat":  "ZW=F",
}

FOREX: dict[str, str] = {
    "eurusd": "EURUSD=X",
    "gbpusd": "GBPUSD=X",
    "usdjpy": "USDJPY=X",
    "usdchf": "USDCHF=X",
    "audusd": "AUDUSD=X",
    "usdcad": "USDCAD=X",
}

REGISTRY: dict[str, dict[str, str]] = {
    "commodities": COMMODITIES,
    "forex":       FOREX,
}


def resolve_ticker(category: str, asset: str) -> str:
    cat = REGISTRY.get(category.lower())
    if not cat:
        raise HTTPException(404, f"Unknown category '{category}'. Valid: {list(REGISTRY)}")
    ticker = cat.get(asset.lower())
    if not ticker:
        raise HTTPException(404, f"Unknown asset '{asset}'. Valid: {sorted(cat)}")
    return ticker


def fetch_history(ticker: str, period: str) -> list[dict]:
    if period not in VALID_PERIODS:
        raise HTTPException(400, f"period must be one of {sorted(VALID_PERIODS)}")
    hist = yf.Ticker(ticker).history(period=period)
    if hist.empty:
        raise HTTPException(502, "No data returned from yfinance")
    return [
        {"date": str(i.date()), "close": round(float(c), 2)}
        for i, c in zip(hist.index, hist["Close"], strict=True)
    ]


def history_response(response: Response, category: str, asset: str, period: str) -> dict:
    ticker = resolve_ticker(category, asset)
    data   = fetch_history(ticker, period)
    cdn_cache(response, CACHE_MARKET)
    return {"ticker": ticker, "asset": asset, "period": period, "data": data}


@app.get("/commodities/{asset}")
def get_commodity(response: Response, asset: str, period: str = "1mo"):
    return history_response(response, "commodities", asset, period)


@app.get("/forex/{pair}")
def get_forex(response: Response, pair: str, period: str = "1mo"):
    return history_response(response, "forex", pair, period)


MACRO_COUNTRIES = [
    {"code": "USA", "name": "États-Unis",  "flag": "🇺🇸", "continent": "Amériques"},
    {"code": "CAN", "name": "Canada",      "flag": "🇨🇦", "continent": "Amériques"},
    {"code": "BRA", "name": "Brésil",      "flag": "🇧🇷", "continent": "Amériques"},
    {"code": "JPN", "name": "Japon",       "flag": "🇯🇵", "continent": "Asie-Pacifique"},
    {"code": "CHN", "name": "Chine",       "flag": "🇨🇳", "continent": "Asie-Pacifique"},
    {"code": "IND", "name": "Inde",        "flag": "🇮🇳", "continent": "Asie-Pacifique"},
    {"code": "AUS", "name": "Australie",   "flag": "🇦🇺", "continent": "Asie-Pacifique"},
    {"code": "DEU", "name": "Allemagne",   "flag": "🇩🇪", "continent": "Europe"},
    {"code": "FRA", "name": "France",      "flag": "🇫🇷", "continent": "Europe"},
    {"code": "GBR", "name": "Royaume-Uni", "flag": "🇬🇧", "continent": "Europe"},
    {"code": "CHE", "name": "Suisse",      "flag": "🇨🇭", "continent": "Europe"},
    {"code": "ITA", "name": "Italie",      "flag": "🇮🇹", "continent": "Europe"},
]

MACRO_INDICATORS: dict[str, str] = {
    "gdp_growth":      "NGDP_RPCH",
    "cpi":             "PCPIPCH",
    "unemployment":    "LUR",
    "debt_gdp":        "GGXWDG_NGDP",
    "current_account": "BCA_NGDPD",
}

_IMF_BASE = "https://www.imf.org/external/datamapper/api/v1"
_macro_cache: dict = {"data": None, "ts": 0.0}


def latest_imf_value(values: dict, current_year: int) -> dict | None:
    """Dernière valeur non nulle jusqu'à l'année en cours (le FMI publie aussi des projections)."""
    for year in sorted(values, reverse=True):
        if int(year) <= current_year and values[year] is not None:
            return {"value": round(float(values[year]), 1), "year": str(year)}
    return None


def _fetch_imf_indicator(imf_indicator: str) -> dict[str, dict]:
    """Un appel par indicateur : le FMI renvoie de toute façon tous les pays (filtre pays ignoré)."""
    try:
        r = requests.get(f"{_IMF_BASE}/{imf_indicator}", timeout=15)
        r.raise_for_status()
        return r.json().get("values", {}).get(imf_indicator, {})
    except Exception:  # FMI injoignable : indicateur manquant plutôt qu'erreur
        return {}


@app.get("/nations")
def get_nations(response: Response):
    now = time.time()
    if _macro_cache["data"] and now - _macro_cache["ts"] < CACHE_SLOW:
        cdn_cache(response, CACHE_SLOW)
        return _macro_cache["data"]

    # 5 appels (un par indicateur) au lieu de 60 (pays × indicateurs) : mesuré 0,7 s contre 8 s
    with ThreadPoolExecutor(max_workers=len(MACRO_INDICATORS)) as executor:
        by_indicator = dict(zip(
            MACRO_INDICATORS,
            executor.map(_fetch_imf_indicator, MACRO_INDICATORS.values()),
            strict=True,
        ))

    current_year = int(time.strftime("%Y"))
    country_map  = {
        c["code"]: {
            **c,
            "indicators": {
                key: latest_imf_value(by_indicator[key].get(c["code"], {}), current_year)
                for key in MACRO_INDICATORS
            },
        }
        for c in MACRO_COUNTRIES
    }

    result = [country_map[c["code"]] for c in MACRO_COUNTRIES]
    if any(v for c in result for v in c["indicators"].values()):  # FMI injoignable : on ne fige rien
        _macro_cache["data"] = result
        _macro_cache["ts"] = now
        cdn_cache(response, CACHE_SLOW)
    return result


def _fetch_asset_snapshot(category: str, asset_key: str, ticker: str) -> dict | None:
    try:
        hist = yf.Ticker(ticker).history(period="5d")
        if len(hist) < 2:
            return None
        prev   = float(hist["Close"].iloc[-2])
        curr   = float(hist["Close"].iloc[-1])
        change = (curr - prev) / prev * 100
        return {
            "category":   category,
            "asset":      asset_key,
            "ticker":     ticker,
            "price":      round(curr, 4),
            "change_pct": round(change, 2),
        }
    except Exception:
        return None


_snapshot_cache: dict = {"data": None, "ts": 0.0}


@app.get("/snapshot")
def get_snapshot(response: Response):
    now = time.time()
    if _snapshot_cache["data"] and now - _snapshot_cache["ts"] < CACHE_MARKET:
        cdn_cache(response, CACHE_MARKET)
        return _snapshot_cache["data"]

    # Séquentiel volontairement : yfinance se bloque en multi-thread (mesuré : 1,1 s contre 6,3 s)
    results = [
        item
        for category, assets in REGISTRY.items()
        for asset_key, ticker in assets.items()
        if (item := _fetch_asset_snapshot(category, asset_key, ticker))
    ]
    if results:
        _snapshot_cache["data"] = results
        _snapshot_cache["ts"] = now
        cdn_cache(response, CACHE_MARKET)
    return results


# Modèle disponible chez Groq (vérifier avec client.models.list() : Groq retire régulièrement des modèles)
COMMENTARY_MODEL = "qwen/qwen3.8-27b"


@app.get("/commentary/{category}/{asset}")
def get_commentary(category: str, asset: str, period: str = "1mo"):
    if not _groq_client:
        raise HTTPException(503, "GROQ_KEY not configured")

    ticker = resolve_ticker(category, asset)
    data   = fetch_history(ticker, period)

    first      = data[0]["close"]
    latest     = data[-1]["close"]
    change_pct = (latest - first) / first * 100
    high       = max(p["close"] for p in data)
    low        = min(p["close"] for p in data)

    prompt = (
        f"Le prix de {asset} ({ticker}) a évolué de {change_pct:+.2f}% sur la période {period} "
        f"(de {first:,.2f} à {latest:,.2f}, plus haut {high:,.2f}, plus bas {low:,.2f}).\n\n"
        f"Tu es un analyste financier. Analyse ce mouvement en 2-3 phrases. "
        f"Appuie-toi sur ta connaissance des marchés, des facteurs macro et de l'historique de cet actif. "
        f"Sois direct. Sans titre ni markdown."
    )

    try:
        completion = _groq_client.chat.completions.create(
            model=COMMENTARY_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=250,
            temperature=0.3,
        )
    except Exception as e:
        status = getattr(e, "status_code", 500)
        raise HTTPException(status, f"Groq error: {type(e).__name__}") from e

    return {
        "commentary": (completion.choices[0].message.content or "").strip(),
        "asset": asset,
        "period": period,
    }


CALENDAR_MAX_DAYS = 400



@app.get("/calendar")
def get_calendar_events(response: Response, start: date | None = None, end: date | None = None):
    start = start or date.today() - timedelta(days=1)
    end   = end or start + timedelta(days=90)
    if end < start or (end - start).days > CALENDAR_MAX_DAYS:
        raise HTTPException(400, f"end doit suivre start, sur {CALENDAR_MAX_DAYS} jours maximum")
    result   = get_calendar(start, end)
    complete = all(s["ok"] for s in result.get("sources", {}).values())
    # Le cache protège Forex Factory (HTTP 429) ; une réponse incomplète est gardée moins longtemps
    cdn_cache(response, CACHE_CALENDAR if complete else CACHE_CALENDAR_PARTIAL)
    return result


EXPLAIN_COUNTRIES  = {"USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD", "CNY", "All"}
EXPLAIN_CATEGORIES = {"central_bank", "macro", "speech", "holiday"}


@app.get("/calendar/explain")
def get_event_explanation(response: Response, title: str, country: str, category: str = "macro"):
    title = title.strip()
    if not title or len(title) > 120:
        raise HTTPException(400, "title requis (120 caractères max)")
    if country not in EXPLAIN_COUNTRIES:
        raise HTTPException(400, f"country doit être parmi {sorted(EXPLAIN_COUNTRIES)}")
    if category not in EXPLAIN_CATEGORIES:
        raise HTTPException(400, f"category doit être parmi {sorted(EXPLAIN_CATEGORIES)}")
    if not _groq_client:
        raise HTTPException(503, "GROQ_KEY not configured")

    assets = {key: f"{key} ({ticker})" for cat in REGISTRY.values() for key, ticker in cat.items()}
    try:
        result = explain_event(_groq_client, title, country, category, assets)
    except ExplanationError as e:
        raise HTTPException(502, f"Réponse du modèle inexploitable : {e}") from e
    except Exception as e:
        status = getattr(e, "status_code", 500)
        raise HTTPException(status, f"Groq error: {type(e).__name__}") from e

    locate = {key: (cat, ticker) for cat, items in REGISTRY.items() for key, ticker in items.items()}
    actifs = [{**a, "categorie": locate[a["cle"]][0], "ticker": locate[a["cle"]][1]} for a in result["actifs"]]
    cdn_cache(response, CACHE_FROZEN)
    return {**result, "actifs": actifs}
