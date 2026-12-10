from __future__ import annotations

from datetime import timedelta, timezone
from typing import Optional

# Fuso de referência para fechamento do ciclo dia 10 (sem depender de tzdata no container).
BRT = timezone(timedelta(hours=-3))

# Origens válidas no pipeline Pluggy (excluindo registros estacionados de webhook).
PLUGGY_SOURCES: tuple[str, ...] = ("pluggy", "pluggy_projected")

REVIEW_STATUS_PENDING = "pendente"
REVIEW_STATUS_CONFIRMED = "confirmada"
REVIEW_STATUS_IGNORED = "ignorada"
REVIEWED_STATUSES: tuple[str, str] = (REVIEW_STATUS_CONFIRMED, REVIEW_STATUS_IGNORED)
VALID_REVIEW_STATUSES: frozenset[str] = frozenset(
    {REVIEW_STATUS_PENDING, REVIEW_STATUS_CONFIRMED, REVIEW_STATUS_IGNORED}
)

CARD_KEY_SANTANDER = "santander_aa"
CARD_KEY_ITAU = "itau_azul"
CARD_LABELS: dict[str, str] = {
    CARD_KEY_SANTANDER: "Santander AA",
    CARD_KEY_ITAU: "Itaú Azul",
}

# De-para estático puro da categoria em inglês da Pluggy (lowercase) para as 17 chaves fixas.
PLUGGY_CATEGORY_MAP: dict[str, str] = {
    # alimentacao_casa
    "groceries": "alimentacao_casa",
    "supermarkets": "alimentacao_casa",
    "bakery": "alimentacao_casa",
    # anuidade
    "credit card fees": "anuidade",
    "bank fees": "anuidade",
    "late payment and overdraft costs": "anuidade",
    # assinaturas
    "digital services": "assinaturas",
    "telecommunications": "assinaturas",
    "streaming": "assinaturas",
    "subscriptions": "assinaturas",
    "software": "assinaturas",
    # beleza
    "personal care": "beleza",
    "beauty": "beleza",
    "cosmetics": "beleza",
    # casa
    "housing": "casa",
    "home improvement": "casa",
    "houseware": "casa",
    "furniture": "casa",
    "utilities": "casa",
    "electricity": "casa",
    "water": "casa",
    "internet": "casa",
    # compras
    "shopping": "compras",
    "clothing": "compras",
    "electronics": "compras",
    "department stores": "compras",
    "online shopping": "compras",
    "retail": "compras",
    "pet supplies and vet": "compras",
    # delivery
    "food delivery": "delivery",
    # diversao-comida
    "eating out": "diversao-comida",
    "restaurants": "diversao-comida",
    "cafes": "diversao-comida",
    "coffee shops": "diversao-comida",
    "bars": "diversao-comida",
    "bars and nightlife": "diversao-comida",
    "fast food": "diversao-comida",
    # diversao-lazer
    "entertainment": "diversao-lazer",
    "cinema": "diversao-lazer",
    "cinema, theater and concerts": "diversao-lazer",
    "events": "diversao-lazer",
    "hobbies": "diversao-lazer",
    "games": "diversao-lazer",
    "leisure": "diversao-lazer",
    "gambling": "diversao-lazer",
    # educacao
    "education": "educacao",
    "books": "educacao",
    "bookstores": "educacao",
    "courses": "educacao",
    "tuition": "educacao",
    # esporte
    "sports": "esporte",
    "sports goods": "esporte",
    "gym": "esporte",
    "gyms and fitness centers": "esporte",
    "fitness": "esporte",
    # marketing
    "marketing": "marketing",
    "advertising": "marketing",
    # saude
    "healthcare": "saude",
    "pharmacy": "saude",
    "hospital": "saude",
    "hospital clinics and labs": "saude",
    "doctor": "saude",
    "dentist": "saude",
    "health insurance": "saude",
    # seguro_carro
    "auto insurance": "seguro_carro",
    "car insurance": "seguro_carro",
    "vehicle insurance": "seguro_carro",
    "insurance": "seguro_carro",
    # transp(ub+gas+vel+ccr)
    "taxi and ride-hailing": "transp(ub+gas+vel+ccr)",
    "public transit": "transp(ub+gas+vel+ccr)",
    "public transportation": "transp(ub+gas+vel+ccr)",
    "gas stations": "transp(ub+gas+vel+ccr)",
    "fuel": "transp(ub+gas+vel+ccr)",
    "parking": "transp(ub+gas+vel+ccr)",
    "tolls": "transp(ub+gas+vel+ccr)",
    "tolls and in vehicle payment": "transp(ub+gas+vel+ccr)",
    "transportation": "transp(ub+gas+vel+ccr)",
    "automotive": "transp(ub+gas+vel+ccr)",
    # viagem
    "airport and airlines": "viagem",
    "hotels": "viagem",
    "lodging": "viagem",
    "travel": "viagem",
    "car rental": "viagem",
}


def map_pluggy_category(pluggy_category: Optional[str]) -> str:
    """
    Converte a categoria bruta em inglês retornada pela API Meu Pluggy para uma
    das 17 chaves fixas do projeto usando de-para estático puro (sem regras por
    estabelecimento nem aprendizado automático).

    Args:
        pluggy_category: Categoria original retornada pela Pluggy ou `None`.

    Returns:
        Chave exata dentre as 17 categorias fixas (`"outros"` como fallback).
    """
    if not pluggy_category:
        return "outros"
    normalized = pluggy_category.strip().lower()
    if not normalized:
        return "outros"
    return PLUGGY_CATEGORY_MAP.get(normalized, "outros")
