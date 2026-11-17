from typing import Dict, Literal
from pydantic import BaseModel, Field, field_validator
from src.app.services.intel_service import FALLBACK_LIMITS


class LimitsUpdateRequest(BaseModel):
    """
    Schema de requisição para atualização dos limites mensais por categoria.

    Args:
        limits (Dict[str, int]): Mapeamento de categorias existentes para o limite em centavos.
    """
    limits: Dict[str, int] = Field(
        ...,
        description="Mapeamento de categoria (chave de FALLBACK_LIMITS) para valor em centavos (>= 0)",
    )

    @field_validator("limits", mode="before")
    @classmethod
    def validate_limits(cls, v: Dict[str, int]) -> Dict[str, int]:
        """
        Valida se o dicionário contém apenas categorias existentes em FALLBACK_LIMITS
        e se todos os valores em centavos são inteiros não-negativos.

        Args:
            v (Dict[str, int]): Dicionário de limites enviado na requisição.

        Returns:
            Dict[str, int]: Dicionário validado.
        """
        if not isinstance(v, dict) or not v:
            raise ValueError("O dicionário de limites não pode estar vazio.")

        unknown_categories = [cat for cat in v.keys() if cat not in FALLBACK_LIMITS]
        if unknown_categories:
            raise ValueError(
                f"Categorias não permitidas: {', '.join(sorted(unknown_categories))}"
            )

        for cat, amount in v.items():
            if isinstance(amount, bool) or not isinstance(amount, int):
                raise ValueError(f"O limite da categoria '{cat}' deve ser um número inteiro em centavos.")
            if amount < 0 or amount > 2147483647:
                raise ValueError(
                    f"O limite da categoria '{cat}' deve estar entre 0 e 2147483647 centavos."
                )

        return v


class LimitsResponse(BaseModel):
    """
    Schema de resposta contendo os limites mensais das categorias e a soma total em centavos.

    Args:
        status (Literal["success"]): Status da operação.
        limits (Dict[str, int]): Limites por categoria em centavos.
        total_cents (int): Soma total dos limites em centavos.
    """
    status: Literal["success"] = "success"
    limits: Dict[str, int] = Field(..., description="Limites mensais por categoria em centavos")
    total_cents: int = Field(..., ge=0, description="Soma total de todos os limites em centavos")
