# CLAUDE.md

Chrysus : visualiseur de marchés (FastAPI + Next.js 15). Voir [README.md](README.md) pour les endpoints et le lancement.

## Conventions

- Tout le texte visible par l'utilisateur est en **français** (UI, messages, prompts LLM).
- Frontend : thème sombre, styles majoritairement inline ; couleurs, périodes et `API_BASE` centralisés dans `frontend/app/lib/constants.ts`.
- API : un seul fichier `api/main.py`. L'alignement manuel des dicts/assignations est voulu — ne pas lancer `ruff format`.

## Pièges

- Le référentiel d'actifs est dupliqué : `REGISTRY` (api/main.py) et `ASSETS` (frontend/app/lib/assets.ts). Toujours modifier les deux ; `api/tests/test_assets_sync.py` vérifie la cohérence.
- Les routes frontend utilisent le ticker Yahoo (`/marches/GC=F`), l'API utilise des clés courtes (`/commodities/gold`) — le lien est `apiPath` dans assets.ts.
- L'API et le frontend sont déployés séparément sur Vercel (`api/vercel.json`) ; le frontend appelle l'API via `NEXT_PUBLIC_API_URL`, l'API autorise l'origine `FRONTEND_URL` (CORS).

## Vérifier

```bash
cd api && pytest && ruff check .     # tests mockés, sans réseau
cd frontend && npm run typecheck && npm run lint
```
