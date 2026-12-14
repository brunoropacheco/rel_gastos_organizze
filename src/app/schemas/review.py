from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from src.app.services.intel_service import FALLBACK_LIMITS


class PendingTransactionItem(BaseModel):
    """Representação serializada de uma transação pendente na fila de revisão."""

    id: int
    date: datetime
    invoice_date: Optional[datetime] = None
    invoice_month: Optional[str] = None
    card_key: str
    card_label: str
    description: str
    amount_cents: int
    installment: Optional[int] = None
    total_installments: Optional[int] = None
    is_projected: bool
    suggested_category: str
    category_name: str


class PendingReviewsResponse(BaseModel):
    """Payload de resposta da listagem de transações pendentes (`GET /api/reviews/pending`)."""

    status: Literal["success"] = "success"
    pending_count: int
    current_cycle_month: str
    categories: list[str]
    items: list[PendingTransactionItem]


class ReviewDecision(BaseModel):
    """Decisão individual de revisão enviada em lote (`confirm` ou `ignore`)."""

    id: int = Field(..., ge=1, description="Identificador da transação pendente")
    action: Literal["confirm", "ignore"] = Field(..., description="Ação de revisão")
    category_name: Optional[str] = Field(
        default=None,
        description="Categoria final dentre as 17 chaves fixas (obrigatória para action='confirm')",
    )

    @model_validator(mode="after")
    def validate_category_for_confirm(self) -> ReviewDecision:
        """
        Valida que toda confirmação informa uma categoria pertencente às 17 chaves
        exatas de `FALLBACK_LIMITS`.

        Args:
            Nenhum.

        Returns:
            A própria instância validada de `ReviewDecision`.

        Raises:
            ValueError: Quando `action == 'confirm'` sem categoria válida.
        """
        if self.action == "confirm":
            if not self.category_name or self.category_name not in FALLBACK_LIMITS:
                raise ValueError(
                    f"Categoria inválida ou ausente para confirmação: {self.category_name!r}"
                )
        return self


class ReviewBatchRequest(BaseModel):
    """Payload de mutação em lote enviado para `POST /api/reviews/batch`."""

    decisions: list[ReviewDecision] = Field(
        ...,
        min_length=1,
        description="Lista não vazia de decisões sem IDs duplicados",
    )

    @field_validator("decisions")
    @classmethod
    def validate_unique_ids(cls, value: list[ReviewDecision]) -> list[ReviewDecision]:
        """
        Garante que não existam IDs duplicados dentro de um mesmo lote de revisão.

        Args:
            value: Lista de decisões enviadas no payload.

        Returns:
            Lista validada de decisões.

        Raises:
            ValueError: Quando algum ID aparece mais de uma vez no lote.
        """
        seen: set[int] = set()
        for decision in value:
            if decision.id in seen:
                raise ValueError(f"ID duplicado no lote de revisão: {decision.id}")
            seen.add(decision.id)
        return value


class ReviewBatchResponse(BaseModel):
    """Resumo retornado após persistência atômica de `POST /api/reviews/batch`."""

    status: Literal["success"] = "success"
    processed: int
    confirmed: int
    ignored: int
    changed_category: int
    remaining_pending: int
