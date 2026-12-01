"""Le référentiel d'actifs existe côté API (markets.REGISTRY) et côté frontend
(frontend/app/lib/assets.ts). Ce test échoue dès que les deux divergent."""

import re
from pathlib import Path

import markets

ASSETS_TS = Path(__file__).resolve().parents[2] / "frontend" / "app" / "lib" / "assets.ts"
ENTRY = re.compile(r'ticker:\s*"([^"]+)".*?apiPath:\s*"/([^/"]+)/([^/"]+)"')


def test_frontend_and_api_registries_match():
    frontend = {(cat, asset): ticker for ticker, cat, asset in ENTRY.findall(ASSETS_TS.read_text(encoding="utf-8"))}
    api = {(cat, asset): ticker for cat, assets in markets.REGISTRY.items() for asset, ticker in assets.items()}
    assert frontend, f"aucun actif trouvé dans {ASSETS_TS}"
    assert frontend == api
