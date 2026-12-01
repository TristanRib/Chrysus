"""Cache HTTP : quatre durées selon la nature de la donnée, identiques en mémoire et sur le CDN Vercel."""

from fastapi import Response

from calendar_sources import CALENDAR_TTL, RETRY_AFTER

CACHE_MARKET           = 60             # prix et historiques
CACHE_CALENDAR         = CALENDAR_TTL   # 1 h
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
