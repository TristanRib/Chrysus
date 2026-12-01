"""Marchés : référentiel des actifs, historiques, instantané du jour et analyse IA (Yahoo Finance + Groq)."""

import time

import yfinance as yf
from fastapi import APIRouter, HTTPException, Response

import llm
from http_cache import CACHE_MARKET, cdn_cache

router = APIRouter()

VALID_PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y"}

# Référentiel dupliqué dans frontend/app/lib/assets.ts — tests/test_assets_sync.py vérifie la cohérence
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


# ── Historiques ───────────────────────────────────────────────────────────────

def history_response(response: Response, category: str, asset: str, period: str) -> dict:
    ticker = resolve_ticker(category, asset)
    data   = fetch_history(ticker, period)
    cdn_cache(response, CACHE_MARKET)
    return {"ticker": ticker, "asset": asset, "period": period, "data": data}


@router.get("/commodities/{asset}")
def get_commodity(response: Response, asset: str, period: str = "1mo"):
    return history_response(response, "commodities", asset, period)


@router.get("/forex/{pair}")
def get_forex(response: Response, pair: str, period: str = "1mo"):
    return history_response(response, "forex", pair, period)


# ── Instantané (Tableau de bord) ──────────────────────────────────────────────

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
    except Exception:  # un actif indisponible ne doit pas faire échouer tout l'instantané
        return None


_snapshot_cache: dict = {"data": None, "ts": 0.0}


@router.get("/snapshot")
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


# ── Analyse IA ────────────────────────────────────────────────────────────────

@router.get("/commentary/{category}/{asset}")
def get_commentary(category: str, asset: str, period: str = "1mo"):
    client = llm.require_client()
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
        completion = client.chat.completions.create(
            model=llm.COMMENTARY_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=250,
            temperature=0.3,
        )
    except Exception as e:
        raise llm.groq_http_error(e) from e

    return {
        "commentary": (completion.choices[0].message.content or "").strip(),
        "asset": asset,
        "period": period,
    }
