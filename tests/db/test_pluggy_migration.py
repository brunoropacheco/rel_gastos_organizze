from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from src.app.core.config import settings


def test_pluggy_cutover_migration_clears_transactions_and_preserves_limits(tmp_path: Path, monkeypatch):
    """
    Valida a migração Alembic `9b7d2e4c1a80` em um banco SQLite temporário:
    - aplica revisões até `46b307df2197` e insere linhas legadas em `transactions` e `limits`
    - executa `upgrade head` e comprova limpeza de `transactions`, preservação de `limits`,
      existência das 8 novas colunas/índices e suporte a `amount_cents` negativo
    - executa `downgrade 46b307df2197` comprovando rollback limpo do schema
    """
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # Sobe até a revisão imediatamente anterior ao corte Pluggy
    command.upgrade(alembic_cfg, "46b307df2197")

    engine = sa.create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO limits (category, limit_cents) VALUES ('casa', 250000), ('viagem', 260000)"
            )
        )
        conn.execute(
            sa.text(
                """
                INSERT INTO transactions (description, amount_cents, date, hash_signature, source, created_at)
                VALUES ('LEGADO ORGANIZZE', 5000, '2026-06-01 10:00:00', 'legacy-hash-1', 'organizze', '2026-06-01 10:00:00')
                """
            )
        )

    # Aplica corte limpo e evolução do schema Pluggy
    command.upgrade(alembic_cfg, "head")

    with engine.begin() as conn:
        tx_count = conn.execute(sa.text("SELECT COUNT(*) FROM transactions")).scalar_one()
        limits_rows = conn.execute(
            sa.text("SELECT category, limit_cents FROM limits ORDER BY category")
        ).all()

        assert tx_count == 0
        assert limits_rows == [("casa", 250000), ("viagem", 260000)]

        inspector = sa.inspect(conn)
        columns = {col["name"] for col in inspector.get_columns("transactions")}
        expected_columns = {
            "external_id",
            "projection_key",
            "card_key",
            "pluggy_category",
            "suggested_category",
            "review_status",
            "is_projected",
            "reviewed_at",
        }
        assert expected_columns.issubset(columns)

        indexes = {idx["name"] for idx in inspector.get_indexes("transactions")}
        expected_indexes = {
            "ix_transactions_external_id",
            "ix_transactions_projection_key",
            "ix_transactions_card_key",
            "ix_transactions_review_status",
            "ix_transactions_review_invoice",
        }
        assert expected_indexes.issubset(indexes)

        # Confirma inserção de estorno negativo sem erro de restrição
        conn.execute(
            sa.text(
                """
                INSERT INTO transactions (
                    description, amount_cents, date, hash_signature, external_id,
                    card_key, suggested_category, category_name, source, created_at
                )
                VALUES (
                    'ESTORNO TESTE', -149000, '2026-12-03 18:00:00', 'pluggy:ext-1', 'ext-1',
                    'santander_aa', 'viagem', 'viagem', 'pluggy', '2026-12-03 18:00:00'
                )
                """
            )
        )
        row = conn.execute(
            sa.text("SELECT amount_cents, review_status, is_projected FROM transactions WHERE external_id = 'ext-1'")
        ).one()
        assert row[0] == -149000
        assert row[1] == "pendente"
        assert bool(row[2]) is False

    # Confirma rollback limpo do schema
    command.downgrade(alembic_cfg, "46b307df2197")

    with engine.begin() as conn:
        inspector = sa.inspect(conn)
        columns_after = {col["name"] for col in inspector.get_columns("transactions")}
        assert "external_id" not in columns_after
        assert "review_status" not in columns_after
        limits_after = conn.execute(
            sa.text("SELECT category, limit_cents FROM limits ORDER BY category")
        ).all()
        assert limits_after == [("casa", 250000), ("viagem", 260000)]

    engine.dispose()
