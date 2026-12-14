from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Index
from sqlmodel import Field, SQLModel


class Transaction(SQLModel, table=True):
    """
    Modelo base para transações financeiras consolidando lançamentos sincronizados
    via Meu Pluggy (reais e parcelas projetadas) e registros isolados de webhook.
    """

    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_review_invoice", "review_status", "invoice_date"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    description: str = Field(max_length=255)
    amount_cents: int
    date: datetime
    hash_signature: str = Field(unique=True, index=True, max_length=255)
    external_id: Optional[str] = Field(default=None, unique=True, index=True, max_length=128)
    projection_key: Optional[str] = Field(default=None, unique=True, index=True, max_length=255)
    card_key: Optional[str] = Field(default=None, index=True, max_length=32)
    installment: Optional[int] = Field(default=None)
    total_installments: Optional[int] = Field(default=None)
    credit_card_id: Optional[int] = Field(default=None)
    invoice_date: Optional[datetime] = Field(default=None)
    pluggy_category: Optional[str] = Field(default=None, max_length=100)
    suggested_category: Optional[str] = Field(default=None, max_length=100)
    category_name: Optional[str] = Field(default=None, max_length=100)
    review_status: str = Field(default="pendente", index=True, max_length=20)
    is_projected: bool = Field(default=False)
    source: str = Field(default="webhook", max_length=50)
    reviewed_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def __str__(self) -> str:
        """
        Retorna uma representação legível da transação para depuração.

        Args:
            Nenhum.

        Returns:
            String formatada com identificador, descrição, valor em centavos e data.
        """
        return (
            f"Transaction(id={self.id}, desc={self.description}, "
            f"amount_cents={self.amount_cents}, date={self.date})"
        )
