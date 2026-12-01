"""Configuration lue depuis le .env à la racine du dépôt (importé avant tout module qui en dépend)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

DEFAULT_FRONTEND_URL = "http://localhost:3000"


def frontend_origin(value: str | None) -> str:
    """Origine autorisée par CORS. Une valeur vide ou invalide (ex. un commentaire lu comme valeur
    dans le .env) bloquerait toutes les requêtes du navigateur : on retombe alors sur le défaut."""
    value = (value or "").strip().rstrip("/")
    return value if value.startswith(("http://", "https://")) else DEFAULT_FRONTEND_URL


GROQ_KEY        = os.environ.get("GROQ_KEY", "")
FRONTEND_ORIGIN = frontend_origin(os.environ.get("FRONTEND_URL"))
