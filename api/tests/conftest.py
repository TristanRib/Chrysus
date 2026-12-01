import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main  # noqa: E402


class FakeTicker:
    """Remplace yf.Ticker : renvoie un historique déterministe, sans réseau."""

    closes = [100.0, 101.5, 99.25, 103.0, 104.123]

    def __init__(self, symbol: str):
        self.symbol = symbol

    def history(self, period: str) -> pd.DataFrame:
        index = pd.date_range("2026-01-01", periods=len(self.closes), freq="D")
        return pd.DataFrame({"Close": self.closes}, index=index)


@pytest.fixture(autouse=True)
def reset_caches(monkeypatch):
    monkeypatch.setattr(main, "_snapshot_cache", {"data": None, "ts": 0.0})
    monkeypatch.setattr(main, "_macro_cache", {"data": None, "ts": 0.0})


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main.yf, "Ticker", FakeTicker)
    return TestClient(main.app)
