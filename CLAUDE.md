# CLAUDE.md

Chrysus : visualiseur de marchés (FastAPI + Next.js 15). Voir [README.md](README.md) pour les endpoints et le lancement.

## Conventions

- Tout le texte visible par l'utilisateur est en **français** (UI, messages, prompts LLM).
- Frontend : thème sombre, styles majoritairement inline ; couleurs, périodes et `API_BASE` centralisés dans `frontend/app/lib/constants.ts`.
- API : `api/main.py` (endpoints) + `api/calendar_sources.py` (calendrier : parsers purs + cache) + `api/event_explainer.py` (explications Groq, JSON validé, actifs filtrés sur `REGISTRY`). L'alignement manuel des dicts/assignations est voulu — ne pas lancer `ruff format`.

## Pièges

- Le référentiel d'actifs est dupliqué : `REGISTRY` (api/main.py) et `ASSETS` (frontend/app/lib/assets.ts). Toujours modifier les deux ; `api/tests/test_assets_sync.py` vérifie la cohérence.
- Les routes frontend utilisent le ticker Yahoo (`/marches/GC=F`), l'API utilise des clés courtes (`/commodities/gold`) — le lien est `apiPath` dans assets.ts.
- L'API et le frontend sont déployés séparément sur Vercel (`api/vercel.json`) ; le frontend appelle l'API via `NEXT_PUBLIC_API_URL`, l'API autorise l'origine `FRONTEND_URL` (CORS).

- Calendrier 100 % automatique, aucune donnée saisie à la main : Forex Factory (JSON, semaine en cours seulement), scraping des pages Fed et BCE. Les parsers sont testés sur des extraits HTML : si une page change de structure, `tests/test_calendar.py` ne le verra pas — vérifier `sources[*].ok` de `/calendar`.
- Forex Factory limite fortement le débit (HTTP 429 après quelques requêtes) : ne pas l'appeler en boucle pendant le dev, le cache (1h, 10 min après un échec) est là pour ça. En production, le cache partagé est le CDN Vercel (en-tête `Vercel-CDN-Cache-Control` sur `/calendar`, avec `Vary: Origin` pour ne pas resservir une réponse sans CORS) ; le cache en mémoire ne vaut que pour une instance.

- Groq retire régulièrement des modèles (llama-3.1-8b-instant et compound-mini ont disparu fin 2026) : un `NotFoundError` = modèle retiré. Lister les modèles dispo avec `_groq_client.models.list()` ; les noms sont centralisés dans `COMMENTARY_MODEL` (main.py) et `EXPLAIN_MODEL` (event_explainer.py).

- Cache : quatre durées centralisées en tête de `api/main.py` (`CACHE_MARKET` 1 min, `CACHE_CALENDAR` 1 h / 10 min si source en échec, `CACHE_SLOW` 1 jour, `CACHE_FROZEN` 30 j), identiques en mémoire et sur le CDN via `cdn_cache()`. Pas de cache navigateur (`max-age=0`) : ne pas en réintroduire, le CDN suffit.

## Vérifier

```bash
cd api && pytest && ruff check .     # tests mockés, sans réseau
cd frontend && npm run typecheck && npm run lint
```
