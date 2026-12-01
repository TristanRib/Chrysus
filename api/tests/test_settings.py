import pytest

import settings


@pytest.mark.parametrize("value, expected", [
    (None, "http://localhost:3000"),
    ("", "http://localhost:3000"),
    ("# origine autorisée par CORS", "http://localhost:3000"),
    ("https://chrysus.vercel.app/", "https://chrysus.vercel.app"),
    (" http://localhost:3001 ", "http://localhost:3001"),
])
def test_frontend_origin(value, expected):
    assert settings.frontend_origin(value) == expected


def test_cors_allows_frontend_origin(client):
    r = client.get("/commodities/gold", headers={"Origin": settings.FRONTEND_ORIGIN})
    assert r.headers["access-control-allow-origin"] == settings.FRONTEND_ORIGIN
