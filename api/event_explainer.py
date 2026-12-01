"""Explications pédagogiques des événements du calendrier, générées par Groq.

L'explication ne dépend que du titre, du pays et de la catégorie de l'événement (pas des chiffres
de la semaine) : elle est donc générée une fois puis mise en cache.
"""

import json
import re

# Modèle à raisonnement : plus lent que qwen3.8-27b mais cohérent sur le sens des réactions
# (qwen inversait par ex. l'effet d'un discours accommodant de la BoJ sur le yen). Le résultat est mis en cache.
EXPLAIN_MODEL = "openai/gpt-oss-120b"

COUNTRY_LABELS = {
    "USD": "États-Unis", "EUR": "zone euro", "GBP": "Royaume-Uni", "JPY": "Japon", "CHF": "Suisse",
    "CAD": "Canada", "AUD": "Australie", "NZD": "Nouvelle-Zélande", "CNY": "Chine", "All": "monde",
}

CATEGORY_LABELS = {
    "central_bank": "décision ou communication de banque centrale",
    "macro":        "publication de statistique économique",
    "speech":       "discours d'un responsable",
    "holiday":      "jour férié",
}

_cache: dict[tuple[str, str, str], dict] = {}


class ExplanationError(Exception):
    pass


def build_prompt(title: str, country: str, category: str, assets: dict[str, str]) -> str:
    asset_list = "\n".join(f"- {key} : {name}" for key, name in assets.items())
    return f"""Événement du calendrier économique : « {title} »
Zone : {COUNTRY_LABELS.get(country, country)} (devise {country})
Type : {CATEGORY_LABELS.get(category, category)}

Tu es un analyste financier qui explique les marchés à un particulier curieux mais non spécialiste.
Réponds UNIQUEMENT avec un objet JSON valide, en français, de cette forme :
{{
  "resume": "Ce qu'est cet événement, en 1 à 2 phrases simples.",
  "importance": "Pourquoi les marchés le surveillent, en 1 à 2 phrases.",
  "scenarios": [
    {{"cas": "Résultat supérieur aux attentes", "effet": "Effet probable sur la devise et les marchés."}},
    {{"cas": "Résultat inférieur aux attentes", "effet": "Effet probable sur la devise et les marchés."}}
  ],
  "actifs": [
    {{"cle": "eurusd", "effet": "Comment cet actif réagit typiquement, en une phrase courte."}}
  ]
}}

Règles :
- "scenarios" : exactement 2 cas, adaptés au type d'événement :
  banque centrale → ton plus ferme / plus accommodant que prévu ;
  discours → propos plus fermes / plus accommodants ;
  jour férié → effet sur la liquidité.
- "actifs" : 1 à 3 actifs les plus directement touchés, choisis UNIQUEMENT dans cette liste (utilise la clé exacte) :
{asset_list}
- Pas de markdown, pas de texte hors du JSON. Reste factuel : décris les réactions habituelles, ne prédis pas."""


def parse_explanation(raw: str, allowed_assets: set[str]) -> dict:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ExplanationError("réponse sans JSON")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise ExplanationError("JSON invalide") from e

    def text(value) -> str:
        return value.strip() if isinstance(value, str) else ""

    resume, importance = text(data.get("resume")), text(data.get("importance"))
    if not resume:
        raise ExplanationError("résumé manquant")
    scenarios = [
        {"cas": text(s.get("cas")), "effet": text(s.get("effet"))}
        for s in data.get("scenarios") or [] if isinstance(s, dict)
    ]
    actifs, seen = [], set()
    for a in data.get("actifs") or []:
        key = text(a.get("cle")).lower() if isinstance(a, dict) else ""
        if key in allowed_assets and key not in seen:  # on écarte les actifs inventés par le modèle
            seen.add(key)
            actifs.append({"cle": key, "effet": text(a.get("effet"))})
    return {
        "resume":     resume,
        "importance": importance,
        "scenarios":  [s for s in scenarios if s["cas"] and s["effet"]][:2],
        "actifs":     actifs[:3],
    }


def explain_event(client, title: str, country: str, category: str, assets: dict[str, str]) -> dict:
    """`assets` : {clé API → nom lisible} des actifs suivis par Chrysus (ex. {"gold": "Or (GC=F)"})."""
    key = (title.strip().lower(), country, category)
    if key in _cache:
        return _cache[key]
    completion = client.chat.completions.create(
        model=EXPLAIN_MODEL,
        messages=[{"role": "user", "content": build_prompt(title, country, category, assets)}],
        response_format={"type": "json_object"},
        temperature=0.2,
        max_tokens=2000,           # le raisonnement consomme aussi des tokens
        reasoning_effort="medium",
    )
    result = parse_explanation(completion.choices[0].message.content or "", set(assets))
    _cache[key] = result
    return result
