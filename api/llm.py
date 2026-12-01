"""Client Groq et choix des modèles.

Groq retire régulièrement des modèles (llama-3.1-8b-instant et compound-mini ont disparu fin 2026) :
un NotFoundError signifie « modèle retiré ». Lister les modèles disponibles avec `client.models.list()`.
"""

from fastapi import HTTPException
from groq import Groq

import settings

# Analyse courte d'un actif : rapide, suffisant pour un commentaire de 2-3 phrases
COMMENTARY_MODEL = "qwen/qwen3.8-27b"
# Explications d'événements : modèle à raisonnement, plus lent mais cohérent sur le sens des réactions
# (qwen inversait par ex. l'effet d'un discours accommodant de la BoJ sur le yen). Résultat mis en cache.
EXPLAIN_MODEL = "openai/gpt-oss-120b"

client = Groq(api_key=settings.GROQ_KEY) if settings.GROQ_KEY else None


def require_client() -> Groq:
    """Client Groq, ou 503 si aucune clé n'est configurée. Lu à chaque appel (remplaçable en test)."""
    if client is None:
        raise HTTPException(503, "GROQ_KEY not configured")
    return client


def groq_http_error(e: Exception) -> HTTPException:
    """Traduit une erreur du client Groq en réponse HTTP (garde le code d'origine : 429, 404…)."""
    return HTTPException(getattr(e, "status_code", 500), f"Groq error: {type(e).__name__}")
