from datetime import date, datetime, timezone
import logging

import httpx
import pytest
import respx
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from src.app.core.config import settings
from src.app.models.transaction import Transaction
from src.app.services.pluggy_client import PluggyClient
from src.app.services.sync_service import (
    PluggySyncSummary,
    get_current_cycle_month,
    run_sync_and_reconcile,
)

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@pytest.fixture(autouse=True)
def setup_db_and_settings(monkeypatch):
    """Cria banco SQLite em memória limpo e configura IDs Pluggy de teste."""
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(settings, "pluggy_client_id", "test-cid")
    monkeypatch.setattr(settings, "pluggy_client_secret", "ultra-secret-pluggy")
    monkeypatch.setattr(settings, "pluggy_item_id_santander", "item-santander")
    monkeypatch.setattr(settings, "pluggy_item_id_itau", "item-itau")
    monkeypatch.setattr(settings, "pluggy_account_id_santander", None)
    monkeypatch.setattr(settings, "pluggy_account_id_itau", None)
    monkeypatch.setattr(settings, "pluggy_api_base_url", "https://api.pluggy.ai")
    yield
    SQLModel.metadata.drop_all(engine)


def _mock_basic_accounts(mock: respx.MockRouter) -> None:
    """Registra autenticação e contas padrão dos dois cartões no router respx."""
    mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "session-secret-key"}))
    mock.get("/accounts", params={"itemId": "item-santander", "type": "CREDIT"}).mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "acc-santander-aa",
                        "name": "AADVANTAGE MASTERCARD BLACK",
                        "number": "7444",
                        "balance": 5000.0,
                    }
                ]
            },
        )
    )
    mock.get("/accounts", params={"itemId": "item-itau", "type": "CREDIT"}).mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "acc-itau-azul",
                        "name": "AZUL ITAU VISA INFINITE",
                        "number": "0185",
                        "balance": 1200.0,
                    }
                ]
            },
        )
    )


def test_get_current_cycle_month_day_10_rule():
    """Valida a regra de fechamento no dia 10 para virada de competência."""
    assert get_current_cycle_month(date(2026, 12, 10)) == "2026-12"
    assert get_current_cycle_month(date(2026, 12, 11)) == "2027-01"
    assert get_current_cycle_month(date(2026, 1, 1)) == "2026-01"


@pytest.mark.asyncio
async def test_sync_temporal_cutoff_filters_signed_cents_and_itau_forecast(caplog):
    """
    Valida em conjunto:
    - corte de faturas históricas anteriores ao ciclo atual
    - descarte de pagamentos de fatura e fantasmas 0001
    - compras positivas e estornos negativos em centavos assinados
    - PENDING Santander ignorando billForecastDate do mês anterior
    - PENDING Itaú respeitando billForecastDate (atual e futuro) sem projeção artificial
    - telemetria pluggy_sync_summary sem valores monetários nem segredos
    """
    caplog.set_level(logging.INFO, logger="src.app.services.sync_service")

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_basic_accounts(mock)
        mock.get("/bills", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {"id": "bill-sant-nov", "dueDate": "2026-11-10T00:00:00.000Z"},
                        {"id": "bill-sant-out", "dueDate": "2026-10-10T00:00:00.000Z"},
                    ]
                },
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        # Histórica (fatura fechada Nov < Dez) -> ignorada no DB
                        {
                            "id": "sant-hist-1",
                            "description": "COMPRA ANTIGA",
                            "amount": 99.90,
                            "date": "2026-10-20T12:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {"billId": "bill-sant-nov"},
                        },
                        # Fantasma Santander (0001 + billPostDate None) -> descartado
                        {
                            "id": "sant-phantom-1",
                            "description": "REGISTRO FANTASMA",
                            "amount": 50.00,
                            "date": "2026-12-01T12:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": None,
                                "billForecastDate": "0001-01-01T00:00:00.000Z",
                                "billPostDate": None,
                            },
                        },
                        # Pagamento de fatura Santander -> descartado
                        {
                            "id": "sant-pay-1",
                            "description": "PAGAMENTO DE FATURA",
                            "amount": -5000.00,
                            "date": "2026-12-02T12:00:00.000Z",
                            "category": "Credit card payment",
                            "creditCardMetadata": {"billId": None},
                        },
                        # PENDING Santander com billForecastDate do mês anterior -> vai para 2026-12
                        {
                            "id": "sant-pend-1",
                            "description": "UBER TRIP",
                            "amount": 45.50,
                            "date": "2026-12-03T14:00:00.000Z",
                            "category": "Taxi and ride-hailing",
                            "creditCardMetadata": {
                                "billId": None,
                                "billForecastDate": "2026-11-10T00:00:00.000Z",
                            },
                        },
                        # Estorno real negativo -> preservado com sinal negativo
                        {
                            "id": "sant-refund-1",
                            "description": "BOOKING.COM",
                            "amount": -1490.00,
                            "date": "2026-12-03T18:20:00.000Z",
                            "category": "Lodging",
                            "creditCardMetadata": {
                                "billId": None,
                                "billForecastDate": "2026-11-10T00:00:00.000Z",
                            },
                        },
                    ],
                    "next": None,
                },
            )
        )

        mock.get("/bills", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "bill-itau-nov", "dueDate": "2026-11-10T00:00:00.000Z"}]},
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        # Parcela anterior fechada no Itaú -> NÃO deve gerar projeção artificial
                        {
                            "id": "itau-hist-parc",
                            "description": "LEROY MERLIN 02/04",
                            "amount": 285.59,
                            "date": "2026-10-15T10:00:00.000Z",
                            "category": "Home improvement",
                            "creditCardMetadata": {
                                "billId": "bill-itau-nov",
                                "installmentNumber": 2,
                                "totalInstallments": 4,
                            },
                        },
                        # Pagamento com saldo Itaú -> descartado
                        {
                            "id": "itau-pay-1",
                            "description": "PAGAMENTO COM SALDO",
                            "amount": -1150.29,
                            "date": "2026-12-01T10:00:00.000Z",
                            "category": "Transfers",
                            "creditCardMetadata": {"billId": None},
                        },
                        # Parcela atual Itaú (billForecastDate = 2026-12)
                        {
                            "id": "itau-pend-cur",
                            "description": "LEROY MERLIN 03/04",
                            "amount": 285.59,
                            "date": "2026-12-01T10:00:00.000Z",
                            "category": "Home improvement",
                            "creditCardMetadata": {
                                "billId": None,
                                "billForecastDate": "2026-12-10T00:00:00.000Z",
                                "installmentNumber": 3,
                                "totalInstallments": 4,
                            },
                        },
                        # Parcela futura Itaú (billForecastDate = 2027-01) -> alocada em 2027-01
                        {
                            "id": "itau-pend-fut",
                            "description": "LEROY MERLIN 04/04",
                            "amount": 285.59,
                            "date": "2026-12-01T10:00:00.000Z",
                            "category": "Unmapped Future Category",
                            "creditCardMetadata": {
                                "billId": None,
                                "billForecastDate": "2027-01-10T00:00:00.000Z",
                                "installmentNumber": 4,
                                "totalInstallments": 4,
                            },
                        },
                    ],
                    "next": None,
                },
            )
        )

        with Session(engine) as session:
            async with PluggyClient(
                client_id="test-cid",
                client_secret="ultra-secret-pluggy",
                retry_delay=0.0,
            ) as client:
                summary = await run_sync_and_reconcile(
                    session,
                    client=client,
                    reference_date=date(2026, 12, 4),
                )

            txs = {tx.external_id: tx for tx in session.exec(select(Transaction)).all()}

    assert summary.status == "ok"
    assert summary.cards_processed == 2
    assert summary.inserted_pending == 4
    assert summary.projected_confirmed == 0
    assert summary.projected_pending == 0
    assert summary.skipped_historical == 2
    assert summary.skipped_phantoms == 1
    assert summary.skipped_payments == 2

    # Nenhuma transação histórica ou fantasma ou pagamento foi gravada
    assert set(txs.keys()) == {"sant-pend-1", "sant-refund-1", "itau-pend-cur", "itau-pend-fut"}

    # Santander PENDING alocado em 2026-12 ignorando billForecastDate de 2026-11
    uber = txs["sant-pend-1"]
    assert uber.amount_cents == 4550
    assert uber.invoice_date.year == 2026 and uber.invoice_date.month == 12
    assert uber.suggested_category == "transp(ub+gas+vel+ccr)"
    assert uber.category_name == "transp(ub+gas+vel+ccr)"
    assert uber.review_status == "pendente"
    assert uber.source == "pluggy"

    # Estorno negativo preservado
    booking = txs["sant-refund-1"]
    assert booking.amount_cents == -149000
    assert booking.suggested_category == "viagem"
    assert booking.review_status == "pendente"

    # Itaú atual em 2026-12 e futuro em 2027-01 com fallback 'outros'
    itau_cur = txs["itau-pend-cur"]
    assert itau_cur.invoice_date.year == 2026 and itau_cur.invoice_date.month == 12
    assert itau_cur.suggested_category == "casa"
    assert itau_cur.is_projected is False

    itau_fut = txs["itau-pend-fut"]
    assert itau_fut.invoice_date.year == 2027 and itau_fut.invoice_date.month == 1
    assert itau_fut.suggested_category == "outros"
    assert itau_fut.is_projected is False

    # Telemetria estruturada presente e sem valores monetários individuais nem segredos
    assert "pluggy_sync_summary status=ok cards=2 inserted_pending=4" in caplog.text
    assert "ultra-secret-pluggy" not in caplog.text
    assert "session-secret-key" not in caplog.text
    assert "-149000" not in caplog.text
    assert "4550" not in caplog.text
    assert "telegram=ok" in summary.to_log_line(telegram_status="ok")


@pytest.mark.asyncio
async def test_santander_projection_two_same_merchant_and_inplace_promotion():
    """
    Valida projeção e promoção in-place de parcelas no Santander AA:
    - duas compras distintas no mesmo estabelecimento e mesma fração (2/4 -> 3/4)
    - uma herda confirmação/categoria da parcela anterior e a outra nasce pendente (1º ciclo)
    - re-sync é idempotente sem duplicar projeções
    - no fechamento da fatura, ambas são promovidas in-place preservando status e categoria
      (incluindo preservação de projeção ignorada)
    """
    # Semeia apenas a parcela anterior da compra A como já confirmada com categoria escolhida pelo Bruno
    with Session(engine) as session:
        prev_a = Transaction(
            description="LOJA X 02/04",
            amount_cents=10000,
            date=datetime(2026, 10, 15, 12, 0, tzinfo=timezone.utc),
            invoice_date=datetime(2026, 11, 10, 0, 0, tzinfo=timezone.utc),
            hash_signature="pluggy:sant-prev-a",
            external_id="sant-prev-a",
            card_key="santander_aa",
            installment=2,
            total_installments=4,
            pluggy_category="Shopping",
            suggested_category="compras",
            category_name="casa",  # Bruno havia reclassificado para 'casa'
            review_status="confirmada",
            is_projected=False,
            source="pluggy",
            reviewed_at=datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc),
        )
        session.add(prev_a)
        session.commit()

    # Ciclo aberto (04/12): última fatura fechada é Nov com duas compras em LOJA X (02/04) + compra C (01/03)
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_basic_accounts(mock)
        mock.get("/bills", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "bill-sant-nov", "dueDate": "2026-11-10T00:00:00.000Z"}]},
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "sant-prev-a",
                            "description": "LOJA X 02/04",
                            "amount": 100.00,
                            "date": "2026-10-15T12:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-sant-nov",
                                "installmentNumber": 2,
                                "totalInstallments": 4,
                            },
                        },
                        {
                            "id": "sant-prev-b",
                            "description": "LOJA X 02/04",
                            "amount": 250.00,
                            "date": "2026-10-18T12:00:00.000Z",
                            "category": "Electronics",
                            "creditCardMetadata": {
                                "billId": "bill-sant-nov",
                                "installmentNumber": 2,
                                "totalInstallments": 4,
                            },
                        },
                        {
                            "id": "sant-prev-c",
                            "description": "CLINICA Y 01/03",
                            "amount": 300.00,
                            "date": "2026-10-20T12:00:00.000Z",
                            "category": "Healthcare",
                            "creditCardMetadata": {
                                "billId": "bill-sant-nov",
                                "installmentNumber": 1,
                                "totalInstallments": 3,
                            },
                        },
                    ],
                    "next": None,
                },
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(200, json={"results": [], "next": None})
        )

        with Session(engine) as session:
            async with PluggyClient(client_id="test-cid", client_secret="ultra-secret-pluggy", retry_delay=0.0) as c:
                s1 = await run_sync_and_reconcile(session, client=c, reference_date=date(2026, 12, 4))
                # Segunda execução idêntica no mesmo ciclo não deve duplicar projeções
                s2 = await run_sync_and_reconcile(session, client=c, reference_date=date(2026, 12, 4))

            projs = session.exec(select(Transaction).where(Transaction.is_projected == True)).all()  # noqa: E712

    assert s1.status == "ok"
    assert s1.projected_confirmed == 1
    assert s1.projected_pending == 2
    assert s2.projected_confirmed == 0
    assert s2.projected_pending == 0
    assert len(projs) == 3

    proj_by_amount = {p.amount_cents: p for p in projs}
    proj_a = proj_by_amount[10000]
    proj_b = proj_by_amount[25000]
    proj_c = proj_by_amount[30000]

    assert proj_a.review_status == "confirmada"
    assert proj_a.category_name == "casa"
    assert proj_a.installment == 3 and proj_a.total_installments == 4
    assert proj_a.projection_key == "santander_aa|sant-prev-a|3/4|2026-12"

    assert proj_b.review_status == "pendente"
    assert proj_b.category_name == "compras"
    assert proj_b.suggested_category == "compras"
    assert proj_b.projection_key == "santander_aa|sant-prev-b|3/4|2026-12"

    assert proj_c.review_status == "pendente"
    assert proj_c.category_name == "saude"

    # Simula Bruno ignorando a projeção C antes do fechamento
    with Session(engine) as session:
        db_proj_c = session.get(Transaction, proj_c.id)
        db_proj_c.review_status = "ignorada"
        db_proj_c.reviewed_at = datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)
        session.add(db_proj_c)
        session.commit()

    # Fechamento em 10/12: chega a fatura bill-sant-dez com as 3 parcelas reais
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_basic_accounts(mock)
        mock.get("/bills", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {"id": "bill-sant-dez", "dueDate": "2026-12-10T00:00:00.000Z"},
                        {"id": "bill-sant-nov", "dueDate": "2026-11-10T00:00:00.000Z"},
                    ]
                },
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "sant-real-a3",
                            "description": "LOJA X 03/04",
                            "amount": 100.00,
                            "date": "2026-12-09T12:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-sant-dez",
                                "installmentNumber": 3,
                                "totalInstallments": 4,
                            },
                        },
                        {
                            "id": "sant-real-b3",
                            "description": "LOJA X 03/04",
                            "amount": 250.00,
                            "date": "2026-12-09T12:00:00.000Z",
                            "category": "Electronics",
                            "creditCardMetadata": {
                                "billId": "bill-sant-dez",
                                "installmentNumber": 3,
                                "totalInstallments": 4,
                            },
                        },
                        {
                            "id": "sant-real-c2",
                            "description": "CLINICA Y 02/03",
                            "amount": 300.00,
                            "date": "2026-12-09T12:00:00.000Z",
                            "category": "Healthcare",
                            "creditCardMetadata": {
                                "billId": "bill-sant-dez",
                                "installmentNumber": 2,
                                "totalInstallments": 3,
                            },
                        },
                    ],
                    "next": None,
                },
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(200, json={"results": [], "next": None})
        )

        with Session(engine) as session:
            async with PluggyClient(client_id="test-cid", client_secret="ultra-secret-pluggy", retry_delay=0.0) as c:
                s3 = await run_sync_and_reconcile(session, client=c, reference_date=date(2026, 12, 10))

            dec_txs = [
                tx
                for tx in session.exec(select(Transaction)).all()
                if tx.invoice_date and tx.invoice_date.year == 2026 and tx.invoice_date.month == 12
            ]

    assert s3.status == "ok"
    assert s3.reconciled == 3
    assert len(dec_txs) == 3  # Promoção in-place: zero duplicação na fatura de dezembro!

    by_ext = {tx.external_id: tx for tx in dec_txs}
    real_a = by_ext["sant-real-a3"]
    assert real_a.id == proj_a.id
    assert real_a.is_projected is False
    assert real_a.source == "pluggy"
    assert real_a.projection_key is None
    assert real_a.review_status == "confirmada"
    assert real_a.category_name == "casa"

    real_b = by_ext["sant-real-b3"]
    assert real_b.id == proj_b.id
    assert real_b.is_projected is False
    assert real_b.review_status == "pendente"
    assert real_b.category_name == "compras"

    real_c = by_ext["sant-real-c2"]
    assert real_c.id == proj_c.id
    assert real_c.is_projected is False
    assert real_c.review_status == "ignorada"


@pytest.mark.asyncio
async def test_post_review_immutability_on_resync():
    """Garante que re-syncs nunca sobrescrevem categoria, sugestão ou status de itens revisados."""
    reviewed_ts = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)
    with Session(engine) as session:
        session.add(
            Transaction(
                description="RESTAURANTE Z",
                amount_cents=18000,
                date=datetime(2026, 12, 2, 20, 0, tzinfo=timezone.utc),
                invoice_date=datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc),
                hash_signature="pluggy:tx-imm-1",
                external_id="tx-imm-1",
                card_key="santander_aa",
                pluggy_category="Restaurants",
                suggested_category="diversao-comida",
                category_name="viagem",  # Revisado manualmente pelo Bruno
                review_status="confirmada",
                is_projected=False,
                source="pluggy",
                reviewed_at=reviewed_ts,
            )
        )
        session.add(
            Transaction(
                description="COMPRA IGNORADA",
                amount_cents=5000,
                date=datetime(2026, 12, 2, 21, 0, tzinfo=timezone.utc),
                invoice_date=datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc),
                hash_signature="pluggy:tx-imm-2",
                external_id="tx-imm-2",
                card_key="santander_aa",
                pluggy_category="Shopping",
                suggested_category="compras",
                category_name="compras",
                review_status="ignorada",
                is_projected=False,
                source="pluggy",
                reviewed_at=reviewed_ts,
            )
        )
        session.commit()

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_basic_accounts(mock)
        mock.get("/bills", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "bill-sant-dez", "dueDate": "2026-12-10T00:00:00.000Z"}]},
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-santander-aa"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "tx-imm-1",
                            "description": "RESTAURANTE Z FECHADO",
                            "amount": 180.00,
                            "date": "2026-12-02T20:00:00.000Z",
                            "category": "Food delivery",  # Pluggy mudou categoria no fechamento
                            "creditCardMetadata": {"billId": "bill-sant-dez"},
                        },
                        {
                            "id": "tx-imm-2",
                            "description": "COMPRA IGNORADA FECHADA",
                            "amount": 50.00,
                            "date": "2026-12-02T21:00:00.000Z",
                            "category": "Clothing",
                            "creditCardMetadata": {"billId": "bill-sant-dez"},
                        },
                    ],
                    "next": None,
                },
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau-azul"}).mock(
            return_value=httpx.Response(200, json={"results": [], "next": None})
        )

        with Session(engine) as session:
            async with PluggyClient(client_id="test-cid", client_secret="ultra-secret-pluggy", retry_delay=0.0) as c:
                summary = await run_sync_and_reconcile(session, client=c, reference_date=date(2026, 12, 10))

            tx1 = session.exec(select(Transaction).where(Transaction.external_id == "tx-imm-1")).one()
            tx2 = session.exec(select(Transaction).where(Transaction.external_id == "tx-imm-2")).one()

    assert summary.reconciled == 2
    assert summary.inserted_pending == 0
    assert tx1.category_name == "viagem"
    assert tx1.suggested_category == "diversao-comida"
    assert tx1.review_status == "confirmada"
    assert tx1.reviewed_at.replace(tzinfo=timezone.utc) == reviewed_ts
    assert tx2.review_status == "ignorada"
    assert tx2.suggested_category == "compras"


@pytest.mark.asyncio
async def test_partial_failure_isolates_rollback_per_card_and_auth_failure_preserves_db(caplog):
    """
    Valida isolamento por cartão:
    - se Itaú falhar com 403 (consentimento expirado), Santander é persistido e status='partial'
    - se /auth falhar com 401, banco permanece intacto e status='error' sem vazar segredos
    """
    caplog.set_level(logging.INFO, logger="src.app.services.sync_service")

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "key-partial"}))
        mock.get("/accounts", params={"itemId": "item-santander", "type": "CREDIT"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "acc-sant", "name": "Santander AA", "number": "7444"}]},
            )
        )
        mock.get("/bills", params={"accountId": "acc-sant"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-sant"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "sant-ok-1",
                            "description": "SUPERMERCADO",
                            "amount": 120.00,
                            "date": "2026-12-04T10:00:00.000Z",
                            "category": "Groceries",
                            "creditCardMetadata": {"billId": None},
                        }
                    ],
                    "next": None,
                },
            )
        )
        # Itaú retorna 403 (consentimento Open Finance expirado)
        mock.get("/accounts", params={"itemId": "item-itau", "type": "CREDIT"}).mock(
            return_value=httpx.Response(403, json={"message": "Consent expired ultra-secret-pluggy"})
        )

        with Session(engine) as session:
            async with PluggyClient(client_id="test-cid", client_secret="ultra-secret-pluggy", retry_delay=0.0) as c:
                summary = await run_sync_and_reconcile(session, client=c, reference_date=date(2026, 12, 4))

            saved = session.exec(select(Transaction)).all()

    assert summary.status == "partial"
    assert summary.cards_processed == 1
    assert summary.cards_failed == ["itau_azul"]
    assert len(saved) == 1
    assert saved[0].external_id == "sant-ok-1"
    assert "pluggy_sync_summary status=partial cards=1" in caplog.text
    assert "ultra-secret-pluggy" not in caplog.text

    # Agora testa falha de /auth -> banco mantém exatamente o registro anterior
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(
            return_value=httpx.Response(401, json={"message": "Bad secret ultra-secret-pluggy"})
        )
        with Session(engine) as session:
            async with PluggyClient(client_id="test-cid", client_secret="ultra-secret-pluggy", retry_delay=0.0) as c:
                err_summary = await run_sync_and_reconcile(session, client=c, reference_date=date(2026, 12, 4))

            saved_after = session.exec(select(Transaction)).all()

    assert isinstance(err_summary, PluggySyncSummary)
    assert err_summary.status == "error"
    assert err_summary.cards_processed == 0
    assert len(saved_after) == 1
    assert "ultra-secret-pluggy" not in caplog.text
