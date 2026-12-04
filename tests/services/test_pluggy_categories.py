from src.app.services.intel_service import FALLBACK_LIMITS
from src.app.services.pluggy_categories import PLUGGY_CATEGORY_MAP, map_pluggy_category


def test_all_mapped_categories_exist_in_fallback_limits():
    """Garante que toda categoria destino do de-para estático pertence às 17 chaves fixas."""
    valid_keys = set(FALLBACK_LIMITS.keys())
    for raw_key, target in PLUGGY_CATEGORY_MAP.items():
        assert target in valid_keys, f"Categoria '{target}' (origem '{raw_key}') fora de FALLBACK_LIMITS."


def test_map_pluggy_category_normalizes_case_and_whitespace():
    """Verifica normalização de caixa e espaços no de-para estático puro."""
    assert map_pluggy_category("  Groceries ") == "alimentacao_casa"
    assert map_pluggy_category("CREDIT CARD FEES") == "anuidade"
    assert map_pluggy_category("Internet") == "casa"
    assert map_pluggy_category("Food delivery") == "delivery"
    assert map_pluggy_category("Taxi and ride-hailing") == "transp(ub+gas+vel+ccr)"
    assert map_pluggy_category("Airport and airlines") == "viagem"
    assert map_pluggy_category("Hospital clinics and labs") == "saude"
    assert map_pluggy_category("Marketing") == "marketing"


def test_map_pluggy_category_fallbacks_to_outros():
    """Verifica fallback para 'outros' em categorias não mapeadas, vazias ou nulas."""
    assert map_pluggy_category(None) == "outros"
    assert map_pluggy_category("") == "outros"
    assert map_pluggy_category("   ") == "outros"
    assert map_pluggy_category("Taxes") == "outros"
    assert map_pluggy_category("IOF") == "outros"
    assert map_pluggy_category("Unknown Category") == "outros"
