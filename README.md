# Chrysus

Visualiseur de marchés financiers — cours en temps réel, graphiques, comparaison multi-actifs, indicateurs macro par pays et analyses générées par IA.

## Stack

| Couche    | Technologie                                   |
|-----------|-----------------------------------------------|
| Frontend  | Next.js 15 (App Router), React 19, Recharts   |
| API       | FastAPI                                       |
| Données   | Yahoo Finance (yfinance), FMI (DataMapper)    |
| IA        | Groq (llama-3.1-8b-instant, compound-mini)    |

## Structure

```
chrysus/
├── api/                      # FastAPI — déployée seule sur Vercel (api/vercel.json)
│   ├── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── requirements-dev.txt
└── frontend/                 # Next.js App Router
    └── app/
        ├── dashboard/        # Variations 24h de tous les actifs
        ├── marches/          # Explorer + Comparer
        │   └── [ticker]/     # Graphique + analyse IA par actif
        ├── nations/          # Indicateurs macro FMI
        ├── components/
        └── lib/              # assets.ts (référentiel), constants.ts, utils.ts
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
| `GET /crypto/{coin}`                    | Historique des clôtures                       | `/crypto/bitcoin?period=1y`                      |
| `GET /snapshot`                         | Prix et variation 24h de tous les actifs      | `/snapshot`                                      |
| `GET /nations`                          | Indicateurs macro FMI (cache 1h)              | `/nations`                                       |
| `GET /commentary/{category}/{asset}`    | Analyse IA du mouvement de prix               | `/commentary/crypto/bitcoin?period=1mo&mode=quick` |

**Paramètre `period`** : `1d` `5d` `1mo` `3mo` `6mo` `1y` (défaut `1mo`)

**Paramètre `mode`** (`/commentary`) : `quick` (analyse courte, llama-3.1-8b) ou `detailed` (recherche d'actualité, compound-mini)

**Actifs disponibles**

| Catégorie     | Valeurs acceptées                                       |
|---------------|---------------------------------------------------------|
| `commodities` | `gold` `silver` `oil` `gas` `copper` `wheat`            |
| `forex`       | `eurusd` `gbpusd` `usdjpy` `usdchf` `audusd` `usdcad`   |
| `crypto`      | `bitcoin` `ethereum` `solana` `bnb` `ripple` `cardano`  |

> Le référentiel est défini deux fois : `REGISTRY` dans [api/main.py](api/main.py) et `ASSETS` dans [frontend/app/lib/assets.ts](frontend/app/lib/assets.ts). Ajouter un actif aux deux ; le test `tests/test_assets_sync.py` échoue s'ils divergent.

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
