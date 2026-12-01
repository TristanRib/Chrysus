# Chrysus

Centre d'information sur les marchés financiers — calendrier des événements (banques centrales, statistiques macro), cours en temps réel, graphiques, comparaison multi-actifs, indicateurs macro par pays et analyses générées par IA.

## Stack

| Couche    | Technologie                                   |
|-----------|-----------------------------------------------|
| Frontend  | Next.js 15 (App Router), React 19, Recharts   |
| API       | FastAPI                                       |
| Données   | Yahoo Finance (yfinance), FMI (DataMapper)    |
| Calendrier| Forex Factory (JSON), Fed et BCE (scraping)   |
| IA        | Groq (qwen3.8-27b, gpt-oss-120b)              |

## Structure

```
chrysus/
├── api/                        # FastAPI — déployée seule sur Vercel (api/vercel.json)
│   ├── main.py                 # Création de l'app, CORS, inclusion des routers
│   ├── settings.py             # Configuration (.env)
│   ├── http_cache.py           # Durées de cache + en-têtes CDN
│   ├── llm.py                  # Client Groq et choix des modèles
│   ├── markets.py              # /commodities, /forex, /snapshot, /commentary
│   ├── nations.py              # /nations (FMI)
│   ├── events.py               # /calendar, /calendar/explain
│   ├── calendar_sources.py     # Sources du calendrier (Forex Factory, Fed, BCE)
│   ├── event_explainer.py      # Explications IA des événements
│   ├── tests/                  # Un fichier de test par module
│   ├── requirements.txt
│   └── requirements-dev.txt
└── frontend/                   # Next.js App Router
    └── app/
        ├── page.tsx            # Tableau de bord (accueil)
        ├── calendrier/         # Événements à venir
        ├── marches/            # Explorer + Comparer
        │   └── [ticker]/       # Graphique + analyse IA par actif
        ├── nations/            # Indicateurs macro FMI
        ├── components/
        │   ├── ui/             # Briques génériques (PageHeader, squelettes, ChangeTag…)
        │   ├── layout/         # Header
        │   ├── markets/        # Graphiques, comparaison, analyse IA
        │   └── events/         # Explication, carte « prochaine décision »…
        └── lib/                # api.ts (useApi), assets.ts (référentiel), calendar.ts, constants.ts, format.ts
```

## Configuration

Copier [.env.example](.env.example) :

| Variable              | Fichier                | Rôle                                                   |
|-----------------------|------------------------|--------------------------------------------------------|
| `GROQ_KEY`            | `.env` (racine)        | Clé Groq, requise pour `/commentary` (sinon 503)       |
| `FRONTEND_URL`        | `.env` (racine)        | Origine autorisée par CORS (défaut `http://localhost:3000`) |
| `NEXT_PUBLIC_API_URL` | `frontend/.env.local`  | URL de l'API (défaut `http://localhost:8000`)          |

## Lancer le projet

### API

```bash
cd api
python -m venv .venv
source .venv/bin/activate  # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn main:app --reload
# → http://localhost:8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

## Qualité

```bash
# API (depuis api/, venv activé)
pytest          # tests, yfinance mocké — aucun appel réseau
ruff check .    # lint

# Frontend (depuis frontend/)
npm run typecheck
npm run lint      # ESLint (config Next.js)
```

## API

Base URL : `http://localhost:8000`

| Endpoint                                | Description                                   | Exemple                                          |
|-----------------------------------------|-----------------------------------------------|--------------------------------------------------|
| `GET /commodities/{asset}`              | Historique des clôtures                       | `/commodities/gold?period=1mo`                   |
| `GET /forex/{pair}`                     | Historique des clôtures                       | `/forex/eurusd?period=3mo`                       |
| `GET /snapshot`                         | Prix et variation 24h de tous les actifs      | `/snapshot`                                      |
| `GET /calendar`                        | Événements à venir (défaut : J-1 → J+90)      | `/calendar?start=2026-12-01&end=2027-03-31`      |
| `GET /calendar/explain`                | Explication IA d'un événement (cache 30 j)    | `/calendar/explain?title=CPI%20m/m&country=USD&category=macro` |
| `GET /nations`                          | Indicateurs macro FMI (cache 1h)              | `/nations`                                       |
| `GET /commentary/{category}/{asset}`    | Analyse IA du mouvement de prix               | `/commentary/forex/eurusd?period=1mo` |

**Paramètre `period`** : `1d` `5d` `1mo` `3mo` `6mo` `1y` (défaut `1mo`)

**Actifs disponibles**

| Catégorie     | Valeurs acceptées                                       |
|---------------|---------------------------------------------------------|
| `commodities` | `gold` `silver` `oil` `gas` `copper` `wheat`            |
| `forex`       | `eurusd` `gbpusd` `usdjpy` `usdchf` `audusd` `usdcad`   |

> Le référentiel est défini deux fois : `REGISTRY` dans [api/main.py](api/main.py) et `ASSETS` dans [frontend/app/lib/assets.ts](frontend/app/lib/assets.ts). Ajouter un actif aux deux ; le test `tests/test_assets_sync.py` échoue s'ils divergent.

**`/calendar`** — `{ events, sources, macro_coverage }`. Chaque événement : `datetime` (ISO UTC), `title`, `country` (code devise : `USD`, `EUR`… ou `All`), `category` (`central_bank` `macro` `speech` `holiday`), `impact` (`high` `medium` `low`), `forecast`, `previous`, `source`. Les statistiques macro ne couvrent que la semaine en cours (`macro_coverage`) ; les décisions Fed et BCE sont connues plus d'un an à l'avance.

**`/nations`** — 12 pays, indicateurs : `gdp_growth`, `cpi`, `unemployment`, `debt_gdp`, `current_account` (`{ value, year }` ou `null`).

**Réponse (historique)**

```json
{
  "ticker": "GC=F",
  "asset": "gold",
  "period": "1mo",
  "data": [
    { "date": "2025-04-28", "close": 3291.10 },
    ...
  ]
}
```
