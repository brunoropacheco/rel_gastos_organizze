from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from src.app.services.intel_service import FALLBACK_LIMITS


class TransactionCreate(BaseModel):
    """Schema para criação de uma nova transação a partir do webhook."""

    description: str = Field(..., max_length=255, description="Descrição do gasto")
    amount_cents: int = Field(..., ge=0, le=2147483647, description="Valor em centavos (ex: 1000 = R$ 10,00)")
    date: datetime = Field(..., description="Data e hora da transação")


class TransactionResponse(BaseModel):
    """Schema de resposta após criação de transação."""

    id: int
    description: str
    amount_cents: int
    date: datetime
    source: Literal["webhook", "pluggy", "pluggy_projected"]
    created_at: datetime

    model_config = {
        "from_attributes": True
    }


class CardOption(BaseModel):
    """Opção de cartão monitorado para o filtro da tela de transações."""

    key: str
    label: str


class ReviewedTransactionItem(BaseModel):
    """Representação serializada de uma transação Pluggy revisada (`confirmada` ou `ignorada`)."""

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
    category_is_fallback: bool = False
    review_status: Literal["confirmada", "ignorada"]
    reviewed_at: Optional[datetime] = None


class TransactionListResponse(BaseModel):
    """Payload de resposta da consulta filtrada de transações revisadas (`GET /api/transactions`)."""

    status: Literal["success"] = "success"
    total_count: int
    total_amount_cents: int
    has_more: bool
    limit: int
    offset: int
    current_cycle_month: str
    applied_invoice_month: Optional[str] = None
    available_invoices: list[str]
    categories: list[str]
    cards: list[CardOption]
    has_any_reviewed: bool
    items: list[ReviewedTransactionItem]


class TransactionPatchRequest(BaseModel):
    """Payload de edição retroativa de categoria e/ou status (`PATCH /api/transactions/{id}`)."""

    model_config = {"extra": "forbid"}

    category_name: Optional[str] = Field(
        default=None,
        description="Nova categoria dentre as 17 chaves fixas de FALLBACK_LIMITS",
    )
    review_status: Optional[Literal["confirmada", "ignorada"]] = Field(
        default=None,
        description="Novo status revisado ('confirmada' ou 'ignorada')",
    )

    @model_validator(mode="after")
    def validate_patch_fields(self) -> "TransactionPatchRequest":
        """
        Valida que pelo menos um campo mutável foi informado e que `category_name`,
        quando presente, pertence às 17 chaves exatas de `FALLBACK_LIMITS`.

        Args:
            Nenhum.

        Returns:
            A própria instância validada de `TransactionPatchRequest`.

        Raises:
            ValueError: Quando nenhum campo é informado ou a categoria é inválida.
        """
        if self.category_name is None and self.review_status is None:
            raise ValueError("Informe ao menos 'category_name' ou 'review_status'.")
        if self.category_name is not None and self.category_name not in FALLBACK_LIMITS:
            raise ValueError(f"Categoria inválida: {self.category_name!r}")
        return self


class TransactionPatchResponse(BaseModel):
    """Payload de resposta após edição retroativa (`PATCH /api/transactions/{id}`)."""

    status: Literal["success"] = "success"
    changed: bool
    item: ReviewedTransactionItem
