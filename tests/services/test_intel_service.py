import datetime
import logging

import pytest
import pytest_asyncio
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel.pool import StaticPool

from src.app.models.limit import CategoryLimit
from src.app.models.transaction import Transaction
from src.app.services import intel_service
from src.app.services.intel_service import (
    FALLBACK_LIMITS,
    calculate_burn_rate_velocity,
    get_current_month_spent,
    get_monthly_limits,
    get_total_limits,
)


@pytest_asyncio.fixture
async def async_engine():
    """Cria uma engine assíncrona isolada em SQLite em memória para cada teste."""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)
    await engine.dispose()


@pytest.mark.asyncio
async def test_get_monthly_limits_from_db(async_engine):
    """Verifica mesclagem dos limites cadastrados no banco sobre FALLBACK_LIMITS."""
    async with AsyncSession(async_engine) as session:
        session.add(CategoryLimit(category="casa", limit_cents=300000))
        session.add(CategoryLimit(category="saude", limit_cents=95000))
        await session.commit()

        limits = await get_monthly_limits(session)
        assert limits["casa"] == 300000
        assert limits["saude"] == 95000
        assert limits["viagem"] == FALLBACK_LIMITS["viagem"]
        assert len(limits) == 17


@pytest.mark.asyncio
async def test_get_monthly_limits_fallback_empty(async_engine):
    """Verifica uso integral do fallback quando a tabela de limites está vazia."""
    async with AsyncSession(async_engine) as session:
        limits = await get_monthly_limits(session)
        assert limits == FALLBACK_LIMITS


@pytest.mark.asyncio
async def test_get_monthly_limits_fallback_error(async_engine, monkeypatch):
    """Verifica acionamento do fallback em erro de conexão (OperationalError)."""
    async with AsyncSession(async_engine) as session:
        async def mock_exec(*args, **kwargs):
            raise OperationalError("Mock connection error", params=None, orig=None)

        monkeypatch.setattr(session, "exec", mock_exec)
        limits = await get_monthly_limits(session)
        assert limits == FALLBACK_LIMITS


@pytest.mark.asyncio
async def test_get_total_limits(async_engine):
    """Verifica soma total dos limites considerando overrides salvos no banco."""
    async with AsyncSession(async_engine) as session:
        session.add(CategoryLimit(category="saude", limit_cents=100000))  # era 70000 (+30000)
        await session.commit()

        total = await get_total_limits(session)
        assert total == sum(FALLBACK_LIMITS.values()) + 30000


@pytest.mark.asyncio
async def test_burn_rate_gate_excludes_pending_ignored_webhook_and_future_and_logs_reconciliation(
    async_engine, caplog
):
    """
    Valida:
    - apenas transações Pluggy/projetadas com review_status='confirmada' do ciclo atual entram no gasto
    - exclui pendentes, ignoradas, webhooks e parcelas confirmadas de ciclos futuros
    - emite log estruturado `cycle_reconciliation` por cartão e pendências
    """
    caplog.set_level(logging.INFO, logger="src.app.services.intel_service")
    inv_dec = datetime.datetime(2026, 12, 10, 0, 0, tzinfo=datetime.timezone.utc)
    inv_jan = datetime.datetime(2027, 1, 10, 0, 0, tzinfo=datetime.timezone.utc)

    async with AsyncSession(async_engine) as session:
        session.add_all(
            [
                # Confirmada Santander real (parcela final 3/3) -> ENTRA
                Transaction(
                    description="AMAZON 03/03",
                    amount_cents=50000,
                    date=datetime.datetime(2026, 12, 1, 10, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_dec,
                    hash_signature="pluggy:s1",
                    external_id="s1",
                    card_key="santander_aa",
                    category_name="compras",
                    review_status="confirmada",
                    source="pluggy",
                    is_projected=False,
                    installment=3,
                    total_installments=3,
                ),
                # Confirmada Santander projetada (parcela 2/4) -> ENTRA
                Transaction(
                    description="LOJA PROJ 02/04",
                    amount_cents=30000,
                    date=inv_dec,
                    invoice_date=inv_dec,
                    hash_signature="proj:s2",
                    projection_key="santander_aa|prev|2/4|2026-12",
                    card_key="santander_aa",
                    category_name="casa",
                    review_status="confirmada",
                    source="pluggy_projected",
                    is_projected=True,
                    installment=2,
                    total_installments=4,
                ),
                # Confirmada Itaú real -> ENTRA
                Transaction(
                    description="UBER",
                    amount_cents=20000,
                    date=datetime.datetime(2026, 12, 2, 10, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_dec,
                    hash_signature="pluggy:i1",
                    external_id="i1",
                    card_key="itau_azul",
                    category_name="transp(ub+gas+vel+ccr)",
                    review_status="confirmada",
                    source="pluggy",
                    is_projected=False,
                ),
                # Pendente no ciclo atual -> NÃO entra no gasto, aparece só no log cycle_reconciliation
                Transaction(
                    description="PENDENTE 1",
                    amount_cents=15000,
                    date=datetime.datetime(2026, 12, 3, 10, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_dec,
                    hash_signature="pluggy:p1",
                    external_id="p1",
                    card_key="santander_aa",
                    category_name="compras",
                    review_status="pendente",
                    source="pluggy",
                    installment=2,
                    total_installments=2,
                ),
                # Ignorada no ciclo atual -> NÃO entra em nada
                Transaction(
                    description="IGNORADA 1",
                    amount_cents=99900,
                    date=datetime.datetime(2026, 12, 3, 11, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_dec,
                    hash_signature="pluggy:ign1",
                    external_id="ign1",
                    card_key="santander_aa",
                    category_name="compras",
                    review_status="ignorada",
                    source="pluggy",
                ),
                # Webhook estacionado (mesmo se marcado confirmada) -> ISOLADO
                Transaction(
                    description="APPLE WALLET",
                    amount_cents=88800,
                    date=datetime.datetime(2026, 12, 3, 12, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_dec,
                    hash_signature="webhook:w1",
                    card_key="santander_aa",
                    category_name="delivery",
                    review_status="confirmada",
                    source="webhook",
                ),
                # Parcela futura Itaú já confirmada (Jan/2027) -> NÃO entra no ciclo Dez/2026
                Transaction(
                    description="LEROY MERLIN 04/04",
                    amount_cents=28559,
                    date=datetime.datetime(2026, 12, 1, 10, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_jan,
                    hash_signature="pluggy:i-fut",
                    external_id="i-fut",
                    card_key="itau_azul",
                    category_name="casa",
                    review_status="confirmada",
                    source="pluggy",
                    installment=4,
                    total_installments=4,
                ),
            ]
        )
        await session.commit()

        result = await calculate_burn_rate_velocity(
            session,
            projected_fixed_expenses_cents=0,
            reference_date=datetime.date(2026, 12, 5),
        )

    expected_budget = sum(FALLBACK_LIMITS.values())
    assert result["total_budget_cents"] == expected_budget
    assert result["total_spent_cents"] == 100000  # 50000 + 30000 + 20000
    assert result["remaining_budget_cents"] == expected_budget - 100000
    assert result["days_remaining"] == 5
    assert result["daily_target_cents"] == (expected_budget - 100000) // 5
    assert result["qtde_parcelado"] == 2
    assert result["qtde_ultima_parcela"] == 1
    assert result["categories_data"]["compras"]["spent_cents"] == 50000
    assert result["categories_data"]["casa"]["spent_cents"] == 30000
    assert result["categories_data"]["delivery"]["spent_cents"] == 0

    assert (
        "cycle_reconciliation cycle=2026-12 santander_confirmed_cents=50000 "
        "santander_projected_cents=30000 itau_confirmed_cents=20000 "
        "pending_count=1 pending_cents=15000"
    ) in caplog.text


@pytest.mark.asyncio
async def test_signed_refund_arithmetic_expands_remaining_without_abs(async_engine):
    """
    Valida aritmética assinada sem abs(): estorno confirmado maior que compras
    resulta em gasto líquido negativo na categoria e amplia saldo livre.
    """
    inv_dec = datetime.datetime(2026, 12, 10, 0, 0, tzinfo=datetime.timezone.utc)
    async with AsyncSession(async_engine) as session:
        session.add_all(
            [
                Transaction(
                    description="COMPRA VIAGEM",
                    amount_cents=50000,
                    date=datetime.datetime(2026, 12, 1, 10, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_dec,
                    hash_signature="pluggy:v1",
                    external_id="v1",
                    card_key="santander_aa",
                    category_name="viagem",
                    review_status="confirmada",
                    source="pluggy",
                ),
                Transaction(
                    description="ESTORNO BOOKING",
                    amount_cents=-149000,
                    date=datetime.datetime(2026, 12, 3, 18, 0, tzinfo=datetime.timezone.utc),
                    invoice_date=inv_dec,
                    hash_signature="pluggy:v2",
                    external_id="v2",
                    card_key="santander_aa",
                    category_name="viagem",
                    review_status="confirmada",
                    source="pluggy",
                ),
            ]
        )
        await session.commit()

        result = await calculate_burn_rate_velocity(
            session,
            reference_date=datetime.date(2026, 12, 5),
        )

    expected_budget = sum(FALLBACK_LIMITS.values())
    # Gasto líquido: 50000 - 149000 = -99000 (amplia orçamento em R$ 990,00)
    assert result["total_spent_cents"] == -99000
    assert result["remaining_budget_cents"] == expected_budget + 99000
    assert result["categories_data"]["viagem"]["spent_cents"] == -99000
    assert result["categories_data"]["viagem"]["remaining_cents"] == FALLBACK_LIMITS["viagem"] + 99000


@pytest.mark.asyncio
async def test_default_reference_date_uses_brt_day_10_at_22h_brt(async_engine, monkeypatch):
    """
    Garante que às 22:00 BRT do dia 10 (01:00 UTC do dia 11), o ciclo padrão
    permanece no mês corrente (dia 10) sem virar prematuramente.
    """
    # 2026-12-11 01:00 UTC == 2026-12-10 22:00 BRT
    fixed_utc_now = datetime.datetime(2026, 12, 11, 1, 0, 0, tzinfo=datetime.timezone.utc)

    class FixedDateTime(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return fixed_utc_now.replace(tzinfo=None)
            return fixed_utc_now.astimezone(tz)

    monkeypatch.setattr(intel_service.datetime, "datetime", FixedDateTime)

    inv_dec = datetime.datetime(2026, 12, 10, 0, 0, tzinfo=datetime.timezone.utc)
    async with AsyncSession(async_engine) as session:
        session.add(
            Transaction(
                description="COMPRA DEZ",
                amount_cents=12345,
                date=datetime.datetime(2026, 12, 9, 12, 0, tzinfo=datetime.timezone.utc),
                invoice_date=inv_dec,
                hash_signature="pluggy:brt1",
                external_id="brt1",
                card_key="santander_aa",
                category_name="compras",
                review_status="confirmada",
                source="pluggy",
            )
        )
        await session.commit()

        spent = await get_current_month_spent(session)
        burn = await calculate_burn_rate_velocity(session)

    assert spent["end_date"] == datetime.date(2026, 12, 10)
    assert spent["total"] == 12345
    assert burn["days_remaining"] == 0
    assert burn["total_spent_cents"] == 12345
