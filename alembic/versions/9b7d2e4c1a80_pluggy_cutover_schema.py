"""pluggy cutover schema

Revision ID: 9b7d2e4c1a80
Revises: 46b307df2197
Create Date: 2026-12-04 02:47:30.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9b7d2e4c1a80"
down_revision: Union[str, Sequence[str], None] = "46b307df2197"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Aplica o corte limpo das transações legadas (preservando a tabela `limits`) e
    adiciona as colunas e índices necessários para a ingestão do Meu Pluggy,
    projeção de parcelas e fluxo de revisão.

    Args:
        Nenhum.

    Returns:
        None.
    """
    # Corte limpo das linhas históricas do Organizze e webhooks antigos antes dos índices únicos.
    op.execute(sa.text("DELETE FROM transactions"))

    op.add_column("transactions", sa.Column("external_id", sa.String(length=128), nullable=True))
    op.add_column("transactions", sa.Column("projection_key", sa.String(length=255), nullable=True))
    op.add_column("transactions", sa.Column("card_key", sa.String(length=32), nullable=True))
    op.add_column("transactions", sa.Column("pluggy_category", sa.String(length=100), nullable=True))
    op.add_column("transactions", sa.Column("suggested_category", sa.String(length=100), nullable=True))
    op.add_column(
        "transactions",
        sa.Column("review_status", sa.String(length=20), nullable=False, server_default="pendente"),
    )
    op.add_column(
        "transactions",
        sa.Column("is_projected", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("transactions", sa.Column("reviewed_at", sa.DateTime(), nullable=True))

    op.create_index("ix_transactions_external_id", "transactions", ["external_id"], unique=True)
    op.create_index("ix_transactions_projection_key", "transactions", ["projection_key"], unique=True)
    op.create_index("ix_transactions_card_key", "transactions", ["card_key"], unique=False)
    op.create_index("ix_transactions_review_status", "transactions", ["review_status"], unique=False)
    op.create_index(
        "ix_transactions_review_invoice",
        "transactions",
        ["review_status", "invoice_date"],
        unique=False,
    )


def downgrade() -> None:
    """
    Remove os índices e colunas adicionados para o Meu Pluggy, restaurando o schema
    da revisão anterior (`46b307df2197`). As linhas removidas no corte limpo não são
    restauradas automaticamente.

    Args:
        Nenhum.

    Returns:
        None.
    """
    op.drop_index("ix_transactions_review_invoice", table_name="transactions")
    op.drop_index("ix_transactions_review_status", table_name="transactions")
    op.drop_index("ix_transactions_card_key", table_name="transactions")
    op.drop_index("ix_transactions_projection_key", table_name="transactions")
    op.drop_index("ix_transactions_external_id", table_name="transactions")

    op.drop_column("transactions", "reviewed_at")
    op.drop_column("transactions", "is_projected")
    op.drop_column("transactions", "review_status")
    op.drop_column("transactions", "suggested_category")
    op.drop_column("transactions", "pluggy_category")
    op.drop_column("transactions", "card_key")
    op.drop_column("transactions", "projection_key")
    op.drop_column("transactions", "external_id")
