# CLAUDE.md

Chrysus : centre d'information sur les marchés (FastAPI + Next.js 15) — calendrier des événements, marchés, indicateurs macro. Voir [README.md](README.md) pour les endpoints, la structure et le lancement.

## Conventions

- Tout le texte visible par l'utilisateur est en **français** (UI, messages, prompts LLM). Le code (identifiants) est en anglais.
- API : un module par domaine, chacun avec son `APIRouter` (`markets.py`, `nations.py`, `events.py`), inclus dans `main.py`. Configuration dans `settings.py`, cache dans `http_cache.py`, Groq dans `llm.py`. Ne pas créer de module `calendar.py` : il masquerait le module `calendar` de la bibliothèque standard.
- API : l'alignement manuel des dicts/assignations est voulu — ne pas lancer `ruff format`.
- Frontend : imports via l'alias `@/app/...`, pas de chemins relatifs. Composants rangés par domaine dans `components/` (`ui/`, `layout/`, `markets/`, `events/`) ; `components/ui` = briques génériques (`PageHeader`, `ErrorText`, `MutedText`, `SkeletonBar`, `SkeletonLines`, `ChangeTag`…). Une page = `<main className="page">` + `<PageHeader>`.
- Frontend : appels API toujours via `useApi(path)` (ou `fetchApi` hors composant) de `lib/api.ts`, jamais `fetch` direct. Couleurs (`ACCENT_COLOR` = `--color-accent` en CSS), périodes et `API_BASE` centralisés dans `lib/constants.ts`.

## Pièges

- Le référentiel d'actifs est dupliqué : `REGISTRY` (api/markets.py) et `ASSETS` (frontend/app/lib/assets.ts). Toujours modifier les deux ; `api/tests/test_assets_sync.py` vérifie la cohérence.
- Les routes frontend utilisent le ticker Yahoo (`/marches/GC=F`), l'API utilise des clés courtes (`/commodities/gold`) — le lien est `apiPath` dans assets.ts.
- L'API et le frontend sont déployés séparément sur Vercel (`api/vercel.json`) ; le frontend appelle l'API via `NEXT_PUBLIC_API_URL`, l'API autorise l'origine `FRONTEND_URL` (CORS).
- Le Tableau de bord est la page d'accueil (`app/page.tsx`) ; `/dashboard` redirige vers `/` (next.config.ts). Dans le menu, `/` doit correspondre exactement (sinon actif partout).

- Calendrier 100 % automatique, aucune donnée saisie à la main : Forex Factory (JSON, semaine en cours seulement), scraping des pages Fed et BCE. Les parsers sont testés sur des extraits HTML : si une page change de structure, `tests/test_calendar.py` ne le verra pas — vérifier `sources[*].ok` de `/calendar`.
- Forex Factory limite fortement le débit (HTTP 429 après quelques requêtes) : ne pas l'appeler en boucle pendant le dev, le cache (1h, 10 min après un échec) est là pour ça.

- Groq retire régulièrement des modèles (llama-3.1-8b-instant et compound-mini ont disparu fin 2026) : un `NotFoundError` = modèle retiré. Lister les modèles dispo avec `llm.client.models.list()` ; les noms sont centralisés dans `llm.py`. Qwen est rapide mais s'est trompé sur le sens des réactions (BoJ) : garder gpt-oss-120b pour les explications.
- yfinance se bloque en multi-thread : appels séquentiels dans `/snapshot` (mesuré 1,1 s contre 6,3 s en parallèle).

- Cache : quatre durées dans `http_cache.py` (`CACHE_MARKET` 1 min, `CACHE_CALENDAR` 1 h / 10 min si source en échec, `CACHE_SLOW` 1 jour, `CACHE_FROZEN` 30 j), identiques en mémoire et sur le CDN Vercel via `cdn_cache()` (avec `Vary: Origin` pour ne pas resservir une réponse sans CORS). Le cache mémoire ne vaut que pour une instance serverless. Pas de cache navigateur (`max-age=0`) : ne pas en réintroduire, le CDN suffit.

## Vérifier

```bash
cd api && pytest && ruff check .     # tests mockés, sans réseau
cd frontend && npm run typecheck && npm run lint
```

Ne pas lancer `npm run build` ni supprimer `.next` pendant que `npm run dev` tourne : le serveur de dev renvoie alors des 500 jusqu'à son redémarrage.
