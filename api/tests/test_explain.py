import json
from types import SimpleNamespace

import pytest

import event_explainer as ex
import main

ALLOWED = {"gold", "eurusd", "usdjpy"}

GOOD = {
    "resume": "Le nombre d'emplois créés hors agriculture aux États-Unis.",
    "importance": "Indicateur clé pour la Fed.",
    "scenarios": [
        {"cas": "Supérieur aux attentes", "effet": "Le dollar monte."},
        {"cas": "Inférieur aux attentes", "effet": "Le dollar baisse."},
        {"cas": "Troisième en trop", "effet": "Ignoré."},
    ],
    "actifs": [
        {"cle": "EURUSD", "effet": "Baisse si emploi fort."},
        {"cle": "bitcoin", "effet": "Inventé par le modèle."},
        {"cle": "eurusd", "effet": "Doublon."},
        {"cle": "gold", "effet": "Baisse si emploi fort."},
    ],
}


def test_parse_explanation_filters_and_truncates():
    out = ex.parse_explanation("```json\n" + json.dumps(GOOD) + "\n```", ALLOWED)
    assert out["resume"].startswith("Le nombre")
    assert len(out["scenarios"]) == 2
    assert [a["cle"] for a in out["actifs"]] == ["eurusd", "gold"]


@pytest.mark.parametrize("raw", ["pas de json", "{invalide", json.dumps({"resume": ""})])
def test_parse_explanation_rejects_bad_output(raw):
    with pytest.raises(ex.ExplanationError):
        ex.parse_explanation(raw, ALLOWED)


def test_prompt_lists_allowed_assets():
    prompt = ex.build_prompt("CPI m/m", "USD", "macro", {"gold": "gold (GC=F)"})
    assert "« CPI m/m »" in prompt and "États-Unis" in prompt and "- gold : gold (GC=F)" in prompt


class FakeGroq:
    def __init__(self, content):
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self._content = content

    def _create(self, **kwargs):
        self.calls += 1
        assert kwargs["response_format"] == {"type": "json_object"}
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self._content))])


@pytest.fixture
def groq(monkeypatch):
    fake = FakeGroq(json.dumps(GOOD))
    monkeypatch.setattr(main, "_groq_client", fake)
    monkeypatch.setattr(ex, "_cache", {})
    return fake


def test_explain_endpoint(client, groq):
    params = {"title": "Non-Farm Employment Change", "country": "USD", "category": "macro"}
    r = client.get("/calendar/explain", params=params)
    assert r.status_code == 200
    body = r.json()
    assert body["actifs"][0] == {"cle": "eurusd", "effet": "Baisse si emploi fort.",
                                 "categorie": "forex", "ticker": "EURUSD=X"}
    assert body["actifs"][1]["categorie"] == "commodities"
    assert r.headers["vercel-cdn-cache-control"].startswith("max-age=2592000,")
    assert "origin" in r.headers["vary"].lower()

    client.get("/calendar/explain", params=params)
    assert groq.calls == 1  # deuxième appel servi par le cache


def test_explain_endpoint_bad_model_output(client, groq):
    groq._content = "désolé"
    r = client.get("/calendar/explain", params={"title": "CPI", "country": "USD"})
    assert r.status_code == 502
    assert "vercel-cdn-cache-control" not in r.headers


@pytest.mark.parametrize("params", [
    {"title": "", "country": "USD"},
    {"title": "x" * 121, "country": "USD"},
    {"title": "CPI", "country": "XXX"},
    {"title": "CPI", "country": "USD", "category": "autre"},
])
def test_explain_endpoint_validation(client, groq, params):
    assert client.get("/calendar/explain", params=params).status_code == 400


def test_explain_without_groq_key(client, monkeypatch):
    monkeypatch.setattr(main, "_groq_client", None)
    assert client.get("/calendar/explain", params={"title": "CPI", "country": "USD"}).status_code == 503
