"""Événements : calendrier (banques centrales, statistiques macro) et explications IA.

Nommé `events` et non `calendar` pour ne pas masquer le module `calendar` de la bibliothèque standard.
"""

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Response

import llm
from calendar_sources import get_calendar
from event_explainer import CATEGORY_LABELS, COUNTRY_LABELS, ExplanationError, explain_event
from http_cache import CACHE_CALENDAR, CACHE_CALENDAR_PARTIAL, CACHE_FROZEN, cdn_cache
from markets import REGISTRY

router = APIRouter()

CALENDAR_MAX_DAYS = 400


@router.get("/calendar")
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


EXPLAIN_COUNTRIES  = set(COUNTRY_LABELS)   # une seule liste, dans event_explainer
EXPLAIN_CATEGORIES = set(CATEGORY_LABELS)


@router.get("/calendar/explain")
def get_event_explanation(response: Response, title: str, country: str, category: str = "macro"):
    title = title.strip()
    if not title or len(title) > 120:
        raise HTTPException(400, "title requis (120 caractères max)")
    if country not in EXPLAIN_COUNTRIES:
        raise HTTPException(400, f"country doit être parmi {sorted(EXPLAIN_COUNTRIES)}")
    if category not in EXPLAIN_CATEGORIES:
        raise HTTPException(400, f"category doit être parmi {sorted(EXPLAIN_CATEGORIES)}")
    client = llm.require_client()

    assets = {key: f"{key} ({ticker})" for cat in REGISTRY.values() for key, ticker in cat.items()}
    try:
        result = explain_event(client, title, country, category, assets)
    except ExplanationError as e:
        raise HTTPException(502, f"Réponse du modèle inexploitable : {e}") from e
    except Exception as e:
        raise llm.groq_http_error(e) from e

    locate = {key: (cat, ticker) for cat, items in REGISTRY.items() for key, ticker in items.items()}
    actifs = [{**a, "categorie": locate[a["cle"]][0], "ticker": locate[a["cle"]][1]} for a in result["actifs"]]
    cdn_cache(response, CACHE_FROZEN)
    return {**result, "actifs": actifs}
