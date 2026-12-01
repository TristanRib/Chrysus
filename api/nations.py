"""Nations : indicateurs macro annuels par pays (API DataMapper du FMI)."""

import time
from concurrent.futures import ThreadPoolExecutor

import requests
from fastapi import APIRouter, Response

from http_cache import CACHE_SLOW, cdn_cache

router = APIRouter()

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


@router.get("/nations")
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
    result = [
        {
            **c,
            "indicators": {
                key: latest_imf_value(by_indicator[key].get(c["code"], {}), current_year)
                for key in MACRO_INDICATORS
            },
        }
        for c in MACRO_COUNTRIES
    ]
    if any(v for c in result for v in c["indicators"].values()):  # FMI injoignable : on ne fige rien
        _macro_cache["data"] = result
        _macro_cache["ts"] = now
        cdn_cache(response, CACHE_SLOW)
    return result
