import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import calendar_sources  # noqa: E402
import event_explainer  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402
import markets  # noqa: E402
import nations  # noqa: E402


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
    monkeypatch.setattr(markets, "_snapshot_cache", {"data": None, "ts": 0.0})
    monkeypatch.setattr(nations, "_macro_cache", {"data": None, "ts": 0.0})
    monkeypatch.setattr(event_explainer, "_cache", {})
    monkeypatch.setattr(calendar_sources, "_cache", {})


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(markets.yf, "Ticker", FakeTicker)
    return TestClient(main.app)


@pytest.fixture
def groq(monkeypatch):
    """Installe un faux client Groq : `groq(create)` où `create(**kwargs)` renvoie le texte du modèle
    (ou lève une exception). `groq(None)` simule l'absence de clé."""

    def install(create):
        if create is None:
            monkeypatch.setattr(llm, "client", None)
            return None

        def completions_create(**kwargs):
            content = create(**kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

        fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=completions_create)))
        monkeypatch.setattr(llm, "client", fake)
        return fake

    return install
