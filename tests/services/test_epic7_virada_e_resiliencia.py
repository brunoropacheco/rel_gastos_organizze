from datetime import date, datetime, timedelta, timezone
import logging

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel.pool import StaticPool

import src.app.main as app_main
import src.scripts.run_cron as run_cron
from src.app.core.config import settings
from src.app.core.logging import configure_third_party_loggers
from src.app.db.session import get_session
from src.app.models.transaction import Transaction
from src.app.services.intel_service import FALLBACK_LIMITS, calculate_burn_rate_velocity
from src.app.services.notify_service import (
    MAX_CALLMEBOT_URL_LEN,
    build_callmebot_url,
    format_dual_cycle_report,
    format_health_alert_block,
    format_telegram_message,
    is_dual_cycle_window,
    send_telegram_message,
)
from src.app.services.pluggy_client import PluggyClient, PluggyItemHealth, evaluate_item_health
from src.app.services.report_service import build_and_send_burn_rate_report, generate_burn_rate_report
from src.app.services.sync_service import (
    add_one_month,
    compute_santander_pending_invoice_month,
    fetch_cards_health,
    get_current_cycle_month,
    month_to_invoice_datetime,
    run_sync_and_reconcile,
    subtract_one_month,
)

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@pytest.fixture(autouse=True)
def setup_db_and_env(monkeypatch):
    """Cria banco SQLite em memória limpo e configura credenciais dummy por teste."""
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(settings, "webhook_api_key", "testkey")
    monkeypatch.setattr(settings, "callmebot_user", "@secret_bruno_user")
    monkeypatch.setattr(settings, "pluggy_client_id", "test-cid")
    monkeypatch.setattr(settings, "pluggy_client_secret", "ultra-secret-pluggy-777")
    monkeypatch.setattr(settings, "pluggy_item_id_santander", "item-secret-santander")
    monkeypatch.setattr(settings, "pluggy_item_id_itau", "item-secret-itau")
    monkeypatch.setattr(settings, "pluggy_account_id_santander", None)
    monkeypatch.setattr(settings, "pluggy_account_id_itau", None)
    monkeypatch.setattr(settings, "pluggy_api_base_url", "https://api.pluggy.ai")
    yield
    SQLModel.metadata.drop_all(engine)


def _mock_pluggy_basics(
    mock: respx.MockRouter,
    *,
    santander_item_payload: dict | None = None,
    itau_item_payload: dict | None = None,
) -> None:
    """Registra auth, itens saudáveis e contas de crédito padrão no respx."""
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "pluggy-session-tok"}))
    mock.get("/items/item-secret-santander").mock(
        return_value=httpx.Response(
            200,
            json=santander_item_payload
            or {"id": "item-secret-santander", "status": "UPDATED", "executionStatus": "SUCCESS", "lastUpdatedAt": now_iso},
        )
    )
    mock.get("/items/item-secret-itau").mock(
        return_value=httpx.Response(
            200,
            json=itau_item_payload
            or {"id": "item-secret-itau", "status": "UPDATED", "executionStatus": "SUCCESS", "lastUpdatedAt": now_iso},
        )
    )
    mock.get("/accounts", params={"itemId": "item-secret-santander", "type": "CREDIT"}).mock(
        return_value=httpx.Response(
            200,
            json={"results": [{"id": "acc-san", "name": "AADVANTAGE BLACK", "number": "7444"}]},
        )
    )
    mock.get("/accounts", params={"itemId": "item-secret-itau", "type": "CREDIT"}).mock(
        return_value=httpx.Response(
            200,
            json={"results": [{"id": "acc-itau", "name": "AZUL INFINITE", "number": "0185"}]},
        )
    )


def _seed_tx(
    session: Session,
    *,
    external_id: str | None,
    hash_signature: str,
    description: str,
    amount_cents: int,
    tx_date: datetime,
    invoice_date: datetime,
    card_key: str = "santander_aa",
    suggested_category: str = "compras",
    category_name: str = "compras",
    review_status: str = "confirmada",
    source: str = "pluggy",
    is_projected: bool = False,
    projection_key: str | None = None,
    installment: int | None = None,
    total_installments: int | None = None,
    reviewed_at: datetime | None = None,
) -> int:
    """Insere uma transação de teste no SQLite em memória e retorna seu ID."""
    tx = Transaction(
        description=description,
        amount_cents=amount_cents,
        date=tx_date,
        invoice_date=invoice_date,
        hash_signature=hash_signature,
        external_id=external_id,
        projection_key=projection_key,
        card_key=card_key,
        suggested_category=suggested_category,
        category_name=category_name,
        review_status=review_status,
        source=source,
        is_projected=is_projected,
        installment=installment,
        total_installments=total_installments,
        reviewed_at=reviewed_at,
    )
    session.add(tx)
    session.commit()
    session.refresh(tx)
    return int(tx.id)


# ---------------------------------------------------------------------------
# E07-S1: Corte real dia 8 BRT, prev_cycle_month, projeção antecipada, herança
# ---------------------------------------------------------------------------


def test_month_helpers_and_santander_day8_brt_cutoff_unit():
    """Valida `subtract_one_month` e `compute_santander_pending_invoice_month` em bordas BRT/UTC."""
    assert subtract_one_month("2027-01") == "2026-12"
    assert subtract_one_month("2026-12") == "2026-11"

    # 08/12 23:30 BRT == 09/12 02:30 UTC -> ainda dia 8 BRT -> 2026-12
    dt_day8_night = datetime(2026, 12, 9, 2, 30, tzinfo=timezone.utc)
    assert compute_santander_pending_invoice_month(dt_day8_night, "2026-12") == "2026-12"

    # 09/12 00:15 BRT == 09/12 03:15 UTC -> dia 9 BRT -> 2027-01 (virada de ano!)
    dt_day9_early = datetime(2026, 12, 9, 3, 15, tzinfo=timezone.utc)
    assert compute_santander_pending_invoice_month(dt_day9_early, "2026-12") == "2027-01"

    # Piso card_open_month: compra antiga 05/11 PENDING nunca volta para 2026-11
    dt_old = datetime(2026, 11, 5, 15, 0, tzinfo=timezone.utc)
    assert compute_santander_pending_invoice_month(dt_old, "2026-12") == "2026-12"


@pytest.mark.asyncio
async def test_santander_pending_day8_cutoff_and_itau_untouched():
    """
    Valida E07-FR-01 end-to-end:
    - Santander PENDING dia 8 BRT -> 2026-12; dia 9 BRT -> 2027-01; data ausente -> card_open_month
    - Itaú Azul PENDING dia 9 com billForecastDate=2026-12 continua em 2026-12 (intocado)
    """
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_pluggy_basics(mock)
        mock.get("/bills", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200, json={"results": [{"id": "bill-san-nov", "dueDate": "2026-11-10T00:00:00.000Z"}]}
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "san-d8",
                            "description": "JANTAR DIA 8 NOITE",
                            "amount": 120.0,
                            "date": "2026-12-09T02:30:00.000Z",  # 08/12 23:30 BRT
                            "category": "Eating out",
                            "creditCardMetadata": {"billId": None},
                        },
                        {
                            "id": "san-d9",
                            "description": "CAFE DIA 9 MANHA",
                            "amount": 35.0,
                            "date": "2026-12-09T03:15:00.000Z",  # 09/12 00:15 BRT
                            "category": "Eating out",
                            "creditCardMetadata": {"billId": None},
                        },
                        {
                            "id": "san-nodate",
                            "description": "COMPRA SEM DATA",
                            "amount": 50.0,
                            "date": None,
                            "category": "Shopping",
                            "creditCardMetadata": {"billId": None},
                        },
                    ]
                },
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(
                200, json={"results": [{"id": "bill-itau-nov", "dueDate": "2026-11-10T00:00:00.000Z"}]}
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "itau-d9",
                            "description": "ITAU DIA 9 FATURA DEZ",
                            "amount": 80.0,
                            "date": "2026-12-09T14:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": None,
                                "billForecastDate": "2026-12-10T00:00:00.000Z",
                            },
                        }
                    ]
                },
            )
        )

        with Session(engine) as session:
            await run_sync_and_reconcile(session, reference_date=date(2026, 12, 9), emit_summary_log=False)

    with Session(engine) as session:
        by_ext = {
            tx.external_id: tx
            for tx in session.exec(select(Transaction)).all()
            if tx.external_id is not None
        }
        assert by_ext["san-d8"].invoice_date.strftime("%Y-%m") == "2026-12"
        assert by_ext["san-d9"].invoice_date.strftime("%Y-%m") == "2027-01"
        assert by_ext["san-nodate"].invoice_date.strftime("%Y-%m") == "2026-12"
        assert by_ext["itau-d9"].invoice_date.strftime("%Y-%m") == "2026-12"


@pytest.mark.asyncio
async def test_prev_cycle_reconciliation_official_bill_wins_and_anti_backfill():
    """
    Valida E07-FR-02 + E07-OQ-2 + E07-INV-3 nos dias 11–13 (`ref=2026-12-12`,
    `current=2027-01`, `prev=2026-12`):
    - transação existente tem `invoice_date` corrigido pela verdade oficial (`invoice_date_corrected=1`)
      preservando categoria/status/reviewed_at
    - projeção Santander em `2026-12` é promovida in-place
    - transação inédita de `2026-12` e fatura `2026-11` são descartadas em `skipped_historical` (anti-backfill)
    """
    reviewed_ts = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)
    with Session(engine) as session:
        t_boundary = _seed_tx(
            session,
            external_id="san-boundary",
            hash_signature="pluggy:san-boundary",
            description="COMPRA FRONTEIRA",
            amount_cents=15000,
            tx_date=datetime(2026, 12, 9, 4, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime("2027-01"),  # preliminarmente em Jan
            card_key="santander_aa",
            suggested_category="compras",
            category_name="saude",
            review_status="confirmada",
            reviewed_at=reviewed_ts,
        )
        t_proj_dec = _seed_tx(
            session,
            external_id=None,
            projection_key="santander_aa|p1|2/6|2026-12",
            hash_signature="proj:p1:2/6:2026-12",
            description="LOJA TESTE 2/6",
            amount_cents=10000,
            tx_date=month_to_invoice_datetime("2026-12"),
            invoice_date=month_to_invoice_datetime("2026-12"),
            card_key="santander_aa",
            suggested_category="compras",
            category_name="casa",
            review_status="confirmada",
            source="pluggy_projected",
            is_projected=True,
            installment=2,
            total_installments=6,
            reviewed_at=reviewed_ts,
        )

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_pluggy_basics(mock)
        mock.get("/bills", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {"id": "bill-dec", "dueDate": "2026-12-10T00:00:00.000Z"},
                        {"id": "bill-nov", "dueDate": "2026-11-10T00:00:00.000Z"},
                    ]
                },
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "san-boundary",
                            "description": "COMPRA FRONTEIRA",
                            "amount": 150.0,
                            "date": "2026-12-09T04:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {"billId": "bill-dec"},
                        },
                        {
                            "id": "san-p2-real",
                            "description": "LOJA TESTE 02/06",
                            "amount": 100.0,
                            "date": "2026-12-05T10:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-dec",
                                "installmentNumber": 2,
                                "totalInstallments": 6,
                            },
                        },
                        {
                            "id": "san-unseen-dec",
                            "description": "INEDITA DEZEMBRO",
                            "amount": 75.0,
                            "date": "2026-12-02T10:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {"billId": "bill-dec"},
                        },
                        {
                            "id": "san-old-nov",
                            "description": "ANTIGA NOVEMBRO",
                            "amount": 90.0,
                            "date": "2026-11-02T10:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {"billId": "bill-nov"},
                        },
                    ]
                },
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )

        with Session(engine) as session:
            summary = await run_sync_and_reconcile(
                session,
                reference_date=date(2026, 12, 12),
                emit_summary_log=False,
            )

    assert summary.invoice_date_corrected == 1
    assert summary.reconciled == 2
    assert summary.skipped_historical == 2  # unseen-dec (anti-backfill) + old-nov
    assert summary.inserted_pending == 0
    assert summary.projected_confirmed == 1  # 3/6 projetada em 2027-01 herdando casa/confirmada!

    with Session(engine) as session:
        b_tx = session.get(Transaction, t_boundary)
        assert b_tx.invoice_date.strftime("%Y-%m") == "2026-12"
        assert b_tx.category_name == "saude"
        assert b_tx.suggested_category == "compras"
        assert b_tx.review_status == "confirmada"
        assert b_tx.reviewed_at.replace(tzinfo=timezone.utc) == reviewed_ts

        p_tx = session.get(Transaction, t_proj_dec)
        assert p_tx.external_id == "san-p2-real"
        assert p_tx.is_projected is False
        assert p_tx.source == "pluggy"
        assert p_tx.category_name == "casa"
        assert p_tx.review_status == "confirmada"

        assert session.exec(select(Transaction).where(Transaction.external_id == "san-unseen-dec")).first() is None
        assert session.exec(select(Transaction).where(Transaction.external_id == "san-old-nov")).first() is None


@pytest.mark.asyncio
async def test_early_projection_day9_and_delayed_bills_day11_with_3layer_dedup_and_twins():
    """
    Valida E07-FR-03:
    - Dia 9/12 com card_open_month=2026-12 projeta antecipadamente 2027-01 a partir do DB
      (confirmada herda confirmada; pendente nasce pendente; ignorada e estorno não projetam)
    - Compras gêmeas (mesmo lojista + mesmo valor) geram exatamente 2 projeções (1-para-1)
    - Quando /bills de 2026-12 chega no dia 13/12 com novos prev_tx_ids, Camada 3 evita duplicatas
    """
    inv_dec = month_to_invoice_datetime("2026-12")
    with Session(engine) as session:
        # 2 compras gêmeas confirmadas 2/6 em Dez
        _seed_tx(
            session,
            external_id="twin-1-dec",
            hash_signature="pluggy:twin-1-dec",
            description="AMAZON BR 02/06",
            amount_cents=10000,
            tx_date=datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            category_name="casa",
            review_status="confirmada",
            installment=2,
            total_installments=6,
        )
        _seed_tx(
            session,
            external_id="twin-2-dec",
            hash_signature="pluggy:twin-2-dec",
            description="AMAZON BR 02/06",
            amount_cents=10000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            category_name="compras",
            review_status="confirmada",
            installment=2,
            total_installments=6,
        )
        # Pendente 1/4 -> deve projetar 2/4 pendente
        _seed_tx(
            session,
            external_id="pend-1-dec",
            hash_signature="pluggy:pend-1-dec",
            description="LOJA NOVA 01/04",
            amount_cents=8000,
            tx_date=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            category_name="compras",
            review_status="pendente",
            installment=1,
            total_installments=4,
        )
        # Ignorada e estorno -> NUNCA projetam
        _seed_tx(
            session,
            external_id="ign-1-dec",
            hash_signature="pluggy:ign-1-dec",
            description="IGNORADA 01/03",
            amount_cents=5000,
            tx_date=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            review_status="ignorada",
            installment=1,
            total_installments=3,
        )
        _seed_tx(
            session,
            external_id="ref-1-dec",
            hash_signature="pluggy:ref-1-dec",
            description="ESTORNO 01/03",
            amount_cents=-5000,
            tx_date=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            review_status="confirmada",
            installment=1,
            total_installments=3,
        )

    # 1. Dia 09/12 com /bills ainda em Nov (card_open_month=2026-12) -> projeção antecipada 2027-01
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_pluggy_basics(mock)
        mock.get("/bills", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200, json={"results": [{"id": "bill-nov", "dueDate": "2026-11-10T00:00:00.000Z"}]}
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )

        with Session(engine) as session:
            s_day9 = await run_sync_and_reconcile(
                session, reference_date=date(2026, 12, 9), emit_summary_log=False
            )

    assert s_day9.projected_early == 3
    assert s_day9.projected_confirmed == 2  # 2 gêmeas confirmadas
    assert s_day9.projected_pending == 1    # LOJA NOVA pendente

    # 2. Dia 13/12: /bills de 2026-12 chega com NOVOS UUIDs -> Camada 3 impede duplicação
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_pluggy_basics(mock)
        mock.get("/bills", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200, json={"results": [{"id": "bill-dec", "dueDate": "2026-12-10T00:00:00.000Z"}]}
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "posted-uuid-twin-a",
                            "description": "AMAZON BR 02/06",
                            "amount": 100.0,
                            "date": "2026-12-02T10:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-dec",
                                "installmentNumber": 2,
                                "totalInstallments": 6,
                            },
                        },
                        {
                            "id": "posted-uuid-twin-b",
                            "description": "AMAZON BR 02/06",
                            "amount": 100.0,
                            "date": "2026-12-03T10:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-dec",
                                "installmentNumber": 2,
                                "totalInstallments": 6,
                            },
                        },
                    ]
                },
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )

        with Session(engine) as session:
            s_day13 = await run_sync_and_reconcile(
                session, reference_date=date(2026, 12, 13), emit_summary_log=False
            )

    assert s_day13.projected_confirmed == 0
    assert s_day13.projected_pending == 0
    with Session(engine) as session:
        jan_twins = [
            tx
            for tx in session.exec(
                select(Transaction).where(
                    Transaction.installment == 3,
                    Transaction.total_installments == 6,
                )
            ).all()
            if tx.invoice_date.strftime("%Y-%m") == "2027-01"
        ]
        assert len(jan_twins) == 2


@pytest.mark.asyncio
async def test_delayed_bills_on_day11_triggers_early_projection_for_current_cycle():
    """Valida cenário real de 11/12/2026: /bills atrasado em Nov dispara projeção imediata para 2027-01."""
    inv_dec = month_to_invoice_datetime("2026-12")
    with Session(engine) as session:
        _seed_tx(
            session,
            external_id="san-dec-1-of-5",
            hash_signature="pluggy:san-dec-1-of-5",
            description="MOVEIS 01/05",
            amount_cents=25000,
            tx_date=datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            category_name="casa",
            review_status="confirmada",
            installment=1,
            total_installments=5,
        )

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_pluggy_basics(mock)
        mock.get("/bills", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200, json={"results": [{"id": "bill-nov", "dueDate": "2026-11-10T00:00:00.000Z"}]}
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )

        with Session(engine) as session:
            summary = await run_sync_and_reconcile(
                session, reference_date=date(2026, 12, 11), emit_summary_log=False
            )

    assert summary.projected_early == 1
    assert summary.projected_confirmed == 1
    with Session(engine) as session:
        jan_p2 = session.exec(
            select(Transaction).where(Transaction.installment == 2, Transaction.total_installments == 5)
        ).first()
        assert jan_p2 is not None
        assert jan_p2.invoice_date.strftime("%Y-%m") == "2027-01"
        assert jan_p2.category_name == "casa"
        assert jan_p2.review_status == "confirmada"


@pytest.mark.asyncio
async def test_previous_confirmed_installment_inheritance_with_changed_external_id_and_ignored_guard():
    """
    Valida E07-FR-04:
    - Parcela 1/6 confirmada com `external_id="uuid-pending"` (não nulo!) herda categoria/confirmada
      quando `/bills` fecha trazendo `prev_tx_id="uuid-posted"`
    - Parcela 1/4 com mesmo `external_id` marcada `ignorada` faz 2/4 nascer `pendente`
    """
    inv_dec = month_to_invoice_datetime("2026-12")
    with Session(engine) as session:
        _seed_tx(
            session,
            external_id="uuid-pending-1",
            hash_signature="pluggy:uuid-pending-1",
            description="CLINICA ODONTO 01/06",
            amount_cents=30000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            suggested_category="compras",
            category_name="saude",
            review_status="confirmada",
            installment=1,
            total_installments=6,
        )
        _seed_tx(
            session,
            external_id="uuid-ignored-same",
            hash_signature="pluggy:uuid-ignored-same",
            description="COMPRA IGNORADA 01/04",
            amount_cents=12000,
            tx_date=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            suggested_category="compras",
            category_name="compras",
            review_status="ignorada",
            installment=1,
            total_installments=4,
        )

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_pluggy_basics(mock)
        mock.get("/bills", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200, json={"results": [{"id": "bill-dec", "dueDate": "2026-12-10T00:00:00.000Z"}]}
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "uuid-posted-1",
                            "description": "CLINICA ODONTO 01/06",
                            "amount": 300.0,
                            "date": "2026-12-03T10:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-dec",
                                "installmentNumber": 1,
                                "totalInstallments": 6,
                            },
                        },
                        {
                            "id": "uuid-ignored-same",
                            "description": "COMPRA IGNORADA 01/04",
                            "amount": 120.0,
                            "date": "2026-12-04T10:00:00.000Z",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-dec",
                                "installmentNumber": 1,
                                "totalInstallments": 4,
                            },
                        },
                    ]
                },
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )

        with Session(engine) as session:
            summary = await run_sync_and_reconcile(
                session, reference_date=date(2026, 12, 11), emit_summary_log=False
            )

    assert summary.projected_confirmed == 1
    assert summary.projected_pending == 1
    with Session(engine) as session:
        p2_saude = session.exec(
            select(Transaction).where(Transaction.installment == 2, Transaction.total_installments == 6)
        ).first()
        p2_ign = session.exec(
            select(Transaction).where(Transaction.installment == 2, Transaction.total_installments == 4)
        ).first()
        assert p2_saude.review_status == "confirmada"
        assert p2_saude.category_name == "saude"
        assert p2_ign.review_status == "pendente"


# ---------------------------------------------------------------------------
# E07-S2: Burn-rate por competência, visão dupla Telegram + compactação, /revisao
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_intel_service_explicit_target_cycle_month_signed_cents_and_days_remaining(tmp_path, caplog):
    """Valida E07-FR-05 em `intel_service`: competência explícita, dias restantes e estornos assinados."""
    caplog.set_level(logging.INFO, logger="src.app.services.intel_service")
    db_file = tmp_path / "intel_e07.db"
    sync_eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    async_eng = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    SQLModel.metadata.create_all(sync_eng)

    try:
        with Session(sync_eng) as session:
            _seed_tx(
                session,
                external_id="dec-1",
                hash_signature="pluggy:dec-1",
                description="COMPRA DEZ",
                amount_cents=100000,
                tx_date=datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc),
                invoice_date=month_to_invoice_datetime("2026-12"),
                category_name="compras",
            )
            _seed_tx(
                session,
                external_id="jan-1",
                hash_signature="pluggy:jan-1",
                description="COMPRA JAN DIA 9",
                amount_cents=50000,
                tx_date=datetime(2026, 12, 9, 14, 0, tzinfo=timezone.utc),
                invoice_date=month_to_invoice_datetime("2027-01"),
                category_name="viagem",
            )
            _seed_tx(
                session,
                external_id="jan-ref",
                hash_signature="pluggy:jan-ref",
                description="ESTORNO JAN",
                amount_cents=-20000,
                tx_date=datetime(2026, 12, 9, 15, 0, tzinfo=timezone.utc),
                invoice_date=month_to_invoice_datetime("2027-01"),
                category_name="viagem",
            )

        async with AsyncSession(async_eng) as async_session:
            cur_d9 = await calculate_burn_rate_velocity(
                async_session, reference_date=date(2026, 12, 9), target_cycle_month="2026-12"
            )
            next_d9 = await calculate_burn_rate_velocity(
                async_session, reference_date=date(2026, 12, 9), target_cycle_month="2027-01"
            )
            cur_d10 = await calculate_burn_rate_velocity(
                async_session, reference_date=date(2026, 12, 10), target_cycle_month="2026-12"
            )
            next_d10 = await calculate_burn_rate_velocity(
                async_session, reference_date=date(2026, 12, 10), target_cycle_month="2027-01"
            )

            with pytest.raises(ValueError):
                await calculate_burn_rate_velocity(
                    async_session, reference_date=date(2026, 12, 9), target_cycle_month="2026-13"
                )

        assert cur_d9["cycle_month"] == "2026-12"
        assert cur_d9["days_remaining"] == 1
        assert cur_d9["total_spent_cents"] == 100000

        assert next_d9["cycle_month"] == "2027-01"
        assert next_d9["days_remaining"] == 32
        assert next_d9["total_spent_cents"] == 30000  # 50000 - 20000 (assinado sem abs)
        assert next_d9["categories_data"]["viagem"]["spent_cents"] == 30000

        assert cur_d10["days_remaining"] == 0
        assert next_d10["days_remaining"] == 31

        recon_logs = [r.message for r in caplog.records if "cycle_reconciliation" in r.message]
        assert any("cycle=2026-12" in msg for msg in recon_logs)
        assert any("cycle=2027-01" in msg for msg in recon_logs)
    finally:
        await async_eng.dispose()
        sync_eng.dispose()


def _sample_cycle_stats(
    *,
    cycle_month: str,
    total_spent: int,
    days_remaining: int,
    overrun_cats: dict[str, int] | None = None,
    all_zero: bool = False,
) -> dict:
    """Constrói um dicionário realista de burn-rate com as 17 categorias de FALLBACK_LIMITS."""
    overrun_cats = overrun_cats or {}
    total_budget = sum(FALLBACK_LIMITS.values())
    categories_data = {}
    for cat, limit_cents in FALLBACK_LIMITS.items():
        if limit_cents == 0 and cat not in overrun_cats:
            continue
        spent = 0 if all_zero else overrun_cats.get(cat, 0)
        rem = limit_cents - spent
        categories_data[cat] = {
            "limit_cents": limit_cents,
            "spent_cents": spent,
            "remaining_cents": rem,
            "daily_target": rem // days_remaining if days_remaining > 0 else rem,
        }
    remaining = total_budget - total_spent
    return {
        "cycle_month": cycle_month,
        "total_budget_cents": total_budget,
        "total_spent_cents": total_spent,
        "projected_fixed_expenses_cents": 0,
        "remaining_budget_cents": remaining,
        "days_remaining": days_remaining,
        "daily_target_cents": remaining // days_remaining if days_remaining > 0 else remaining,
        "qtde_parcelado": 4,
        "qtde_ultima_parcela": 1,
        "categories_data": categories_data,
    }


def test_notify_service_dual_cycle_formatting_compaction_and_health_block():
    """
    Valida E07-FR-05, E07-FR-06 e E07-FR-09:
    - `is_dual_cycle_window` verdadeiro somente nos dias 9 e 10
    - mensagem empilhada Nível 0 cabe com folga em `<= 3500` chars URL-encoded
    - cascata forçada N0 -> N1 -> N2 -> N3 nunca excede `max_url_len` e sempre preserva alerta Open Finance
    - próxima fatura zerada exibe resumo de 1 linha
    - bloco de saúde ordena Santander AA antes de Itaú Azul sem expor `itemId` nem códigos crus
    """
    assert is_dual_cycle_window(date(2026, 12, 8)) is False
    assert is_dual_cycle_window(date(2026, 12, 9)) is True
    assert is_dual_cycle_window(date(2026, 12, 10)) is True
    assert is_dual_cycle_window(date(2026, 12, 11)) is False

    cur_stats = _sample_cycle_stats(
        cycle_month="2026-12",
        total_spent=1500000,
        days_remaining=1,
        overrun_cats={"delivery": 110000, "compras": 150000},
    )
    next_stats = _sample_cycle_stats(
        cycle_month="2027-01",
        total_spent=380000,
        days_remaining=32,
        overrun_cats={"casa": 200000, "viagem": -15000},  # estorno negativo em viagem
    )

    alerts = [
        PluggyItemHealth(
            card_key="itau_azul",
            card_label="Itaú Azul",
            status="LOGIN_ERROR",
            execution_status="LOGIN_ERROR",
            last_updated_at=None,
            stale_hours=None,
            is_alert=True,
            alert_reason="auth_error",
        ),
        PluggyItemHealth(
            card_key="santander_aa",
            card_label="Santander AA",
            status="UPDATED",
            execution_status="SUCCESS",
            last_updated_at=datetime.now(timezone.utc) - timedelta(hours=36),
            stale_hours=36.0,
            is_alert=True,
            alert_reason="stale",
        ),
    ]

    rep_d9 = format_dual_cycle_report(
        cur_stats,
        next_stats,
        reference_date=date(2026, 12, 9),
        current_cycle_month="2026-12",
        next_cycle_month="2027-01",
        health_alerts=alerts,
        user_alias="@secret_bruno_user",
    )
    assert rep_d9.mode == "dual"
    assert rep_d9.cycles == ("2026-12", "2027-01")
    assert rep_d9.compaction_level == 0
    assert rep_d9.compacted is False
    assert rep_d9.encoded_len <= MAX_CALLMEBOT_URL_LEN
    assert rep_d9.alerts_count == 2
    assert "📊 *Virada de Ciclo — 09/12*" in rep_d9.text
    assert "🔒 *Fatura Atual — Dez/2026* (fecha em 1d)" in rep_d9.text
    assert "🚀 *Próxima Fatura — Jan/2027* (em andamento)" in rep_d9.text
    assert "⚠️ *Sincronização Open Finance:*" in rep_d9.text
    # Santander AA sempre antes de Itaú Azul
    assert rep_d9.text.index("Santander AA") < rep_d9.text.index("Itaú Azul")
    assert "há 36h sem atualizar (abra o Meu Pluggy)." in rep_d9.text
    assert "erro de conexão/consentimento (reconecte no Meu Pluggy)." in rep_d9.text
    assert "LOGIN_ERROR" not in rep_d9.text
    assert "santander_aa" not in rep_d9.text
    assert "item-secret" not in rep_d9.text

    # Dia 10 (fecha hoje) + próxima fatura zerada
    next_zero = _sample_cycle_stats(
        cycle_month="2027-01", total_spent=0, days_remaining=31, all_zero=True
    )
    rep_d10 = format_dual_cycle_report(
        cur_stats,
        next_zero,
        reference_date=date(2026, 12, 10),
        current_cycle_month="2026-12",
        next_cycle_month="2027-01",
        user_alias="@secret_bruno_user",
    )
    assert "🔒 *Fatura Atual — Dez/2026* (fecha hoje)" in rep_d10.text
    assert "com 100% do limite livre." in rep_d10.text

    # Cascata forçada para Nível 3: reduz max_url_len abaixo de N2 mas acima de N3
    rep_n3 = format_dual_cycle_report(
        cur_stats,
        next_stats,
        reference_date=date(2026, 12, 10),
        current_cycle_month="2026-12",
        next_cycle_month="2027-01",
        health_alerts=alerts,
        max_url_len=1500,
        user_alias="@secret_bruno_user",
    )
    assert rep_n3.compaction_level == 3
    assert rep_n3.compacted is True
    assert rep_n3.encoded_len <= 1500
    assert "Detalhes por categoria omitidos por limite de tamanho." in rep_n3.text
    # Bloco de saúde preservado mesmo no Nível 3!
    assert "⚠️ *Sincronização Open Finance:*" in rep_n3.text

    # Single cycle com alerta preserva formato clássico + rodapé
    single_no_alert = format_telegram_message(cur_stats)
    single_with_alert = format_telegram_message(cur_stats, health_alerts=alerts)
    assert single_with_alert.startswith(single_no_alert)
    assert format_health_alert_block(alerts) in single_with_alert


def test_revisao_api_and_html_invoice_month_and_next_invoice_pill():
    """Valida E07-FR-07: `GET /api/reviews/pending` expõe `current_cycle_month` e `invoice_month`, e SSR de `/revisao` continua limpo."""
    def _override():
        with Session(engine) as session:
            yield session

    prev_override = app_main.app.dependency_overrides.get(get_session)
    app_main.app.dependency_overrides[get_session] = _override
    test_client = TestClient(app_main.app)

    cur_month = get_current_cycle_month()
    next_month = add_one_month(cur_month)

    try:
        with Session(engine) as session:
            _seed_tx(
                session,
                external_id="rev-next-1",
                hash_signature="pluggy:rev-next-1",
                description="COMPRA PRIVADA PROXIMA FATURA",
                amount_cents=12345,
                tx_date=datetime(2026, 12, 9, 14, 0, tzinfo=timezone.utc),
                invoice_date=month_to_invoice_datetime(next_month),
                review_status="pendente",
            )

        res_html = test_client.get("/revisao")
        assert res_html.status_code == 200
        assert "COMPRA PRIVADA PROXIMA FATURA" not in res_html.text
        assert ".pill-next-invoice" in res_html.text
        assert "Próx. fatura" in res_html.text
        assert "Fat. " in res_html.text

        res_api = test_client.get("/api/reviews/pending", headers={"X-API-Key": "testkey"})
        assert res_api.status_code == 200
        body = res_api.json()
        assert body["current_cycle_month"] == cur_month
        assert len(body["items"]) == 1
        assert body["items"][0]["invoice_month"] == next_month
    finally:
        if prev_override is not None:
            app_main.app.dependency_overrides[get_session] = prev_override
        else:
            app_main.app.dependency_overrides.pop(get_session, None)


# ---------------------------------------------------------------------------
# E07-S3: Saúde Pluggy, degradação graciosa, silêncio :30 e higiene de logs HTTP
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_evaluate_item_health_all_states_and_fetch_item_redacts_item_id():
    """Valida E07-FR-08: classificação de saúde e redação de `itemId` em erro HTTP."""
    now = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)

    healthy = evaluate_item_health(
        {"status": "UPDATED", "executionStatus": "SUCCESS", "lastUpdatedAt": "2026-12-11T08:00:00Z"},
        card_key="santander_aa",
        card_label="Santander AA",
        now_utc=now,
    )
    assert healthy.is_alert is False
    assert healthy.stale_hours == 4.0

    stale = evaluate_item_health(
        {"status": "UPDATED", "executionStatus": "SUCCESS", "lastUpdatedAt": "2026-12-09T23:00:00Z"},
        card_key="santander_aa",
        card_label="Santander AA",
        now_utc=now,
    )
    assert stale.is_alert is True
    assert stale.alert_reason == "stale"
    assert stale.stale_hours == 37.0

    auth_err = evaluate_item_health(
        {"status": "LOGIN_ERROR", "executionStatus": "INVALID_CREDENTIALS", "lastUpdatedAt": "2026-12-11T11:00:00Z"},
        card_key="itau_azul",
        card_label="Itaú Azul",
        now_utc=now,
    )
    assert auth_err.is_alert is True
    assert auth_err.alert_reason == "auth_error"

    unavail = evaluate_item_health(
        {"status": "OUTDATED", "executionStatus": "ERROR", "lastUpdatedAt": None},
        card_key="santander_aa",
        card_label="Santander AA",
        now_utc=now,
    )
    assert unavail.is_alert is True
    assert unavail.alert_reason == "unavailable"

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "tok-sec"}))
        mock.get("/items/item-secret-santander").mock(
            return_value=httpx.Response(500, json={"message": "Failed for item-secret-santander"})
        )
        async with PluggyClient(
            client_id="cid",
            client_secret="ultra-secret-pluggy-777",
            max_retries=0,
        ) as pc:
            await pc.authenticate()
            with pytest.raises(Exception) as exc_info:
                await pc.fetch_item("item-secret-santander")
            assert "item-secret-santander" not in str(exc_info.value)
            assert "[REDACTED]" in str(exc_info.value)


@pytest.mark.asyncio
async def test_health_graceful_degradation_hourly_silence_and_report_dispatch(tmp_path, caplog, monkeypatch):
    """
    Valida E07-FR-08, E07-FR-09, E07-INV-4:
    - erro em GET /items não derruba o sync de transações e loga warning sem `itemId`
    - `run_hourly_sync()` (`--sync-only`) registra `pluggy_item_health` com `alert=true` mas NUNCA envia Telegram
    - `build_and_send_burn_rate_report` no dia 9 BRT consulta `fetch_cards_health` e envia 1 mensagem dupla com alerta
    """
    caplog.set_level(logging.INFO)
    db_file = tmp_path / "e07_flow.db"
    sync_eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(sync_eng)
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{db_file}")
    monkeypatch.setattr(run_cron, "engine", sync_eng)

    stale_iso = (datetime.now(timezone.utc) - timedelta(hours=36)).isoformat().replace("+00:00", "Z")

    # 1. Hourly sync (--sync-only): Santander stale > 24h, Itaú /items dá 500 (degrada graciosamente)
    #    NENHUM envio ao Telegram permitido!
    telegram_called = False

    async def _fail_if_telegram_called(_msg: str) -> bool:
        nonlocal telegram_called
        telegram_called = True
        return True

    monkeypatch.setattr(run_cron, "send_telegram_message", _fail_if_telegram_called)

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "tok"}))
        mock.get("/items/item-secret-santander").mock(
            return_value=httpx.Response(
                200,
                json={"id": "item-secret-santander", "status": "UPDATED", "executionStatus": "SUCCESS", "lastUpdatedAt": stale_iso},
            )
        )
        mock.get("/items/item-secret-itau").mock(
            return_value=httpx.Response(500, json={"message": "error item-secret-itau"})
        )
        mock.get("/accounts", params={"itemId": "item-secret-santander", "type": "CREDIT"}).mock(
            return_value=httpx.Response(200, json={"results": [{"id": "acc-san", "name": "AADVANTAGE", "number": "7444"}]})
        )
        mock.get("/accounts", params={"itemId": "item-secret-itau", "type": "CREDIT"}).mock(
            return_value=httpx.Response(200, json={"results": [{"id": "acc-itau", "name": "AZUL", "number": "0185"}]})
        )
        mock.get("/bills", params={"accountId": "acc-san"}).mock(return_value=httpx.Response(200, json={"results": []}))
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(return_value=httpx.Response(200, json={"results": []}))
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(return_value=httpx.Response(200, json={"results": []}))
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(return_value=httpx.Response(200, json={"results": []}))

        summary = await run_cron.run_hourly_sync()

    assert summary.status == "ok"
    assert summary.cards_processed == 2
    assert telegram_called is False
    assert len(summary.item_health) == 1
    assert summary.item_health[0].card_key == "santander_aa"
    assert summary.item_health[0].is_alert is True

    all_logs = "\n".join(r.message for r in caplog.records)
    assert "pluggy_item_health card=santander_aa status=UPDATED" in all_logs
    assert "alert=true" in all_logs
    assert "item-secret-santander" not in all_logs
    assert "item-secret-itau" not in all_logs

    # 2. Disparo sob demanda no dia 9 BRT: usa fetch_cards_health + envia 1 mensagem dupla com alerta
    sent_messages: list[str] = []

    async def _capture_send(text: str) -> bool:
        sent_messages.append(text)
        return True

    monkeypatch.setattr("src.app.services.report_service.send_telegram_message", _capture_send)

    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "tok"}))
        mock.get("/items/item-secret-santander").mock(
            return_value=httpx.Response(
                200,
                json={"id": "item-secret-santander", "status": "UPDATED", "executionStatus": "SUCCESS", "lastUpdatedAt": stale_iso},
            )
        )
        mock.get("/items/item-secret-itau").mock(
            return_value=httpx.Response(
                200,
                json={"id": "item-secret-itau", "status": "UPDATED", "executionStatus": "SUCCESS", "lastUpdatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")},
            )
        )

        caplog.clear()
        ok = await build_and_send_burn_rate_report(reference_date=date(2026, 12, 9))

    assert ok is True
    assert len(sent_messages) == 1
    assert "📊 *Virada de Ciclo — 09/12*" in sent_messages[0]
    assert "⚠️ *Sincronização Open Finance:*" in sent_messages[0]
    assert "Santander AA: há 36h sem atualizar" in sent_messages[0]
    assert "Itaú Azul" not in sent_messages[0]

    dispatch_logs = [r.message for r in caplog.records if "telegram_report_dispatch" in r.message]
    assert len(dispatch_logs) == 1
    assert "mode=dual cycles=2026-12,2027-01" in dispatch_logs[0]
    assert "alerts_count=1 status=ok" in dispatch_logs[0]
    assert "@secret_bruno_user" not in dispatch_logs[0]

    # fetch_cards_health degrada para [] em falha de autenticação sem levantar exceção
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(401, json={"message": "Unauthorized"}))
        degraded = await fetch_cards_health()
    assert degraded == []

    sync_eng.dispose()


@pytest.mark.asyncio
async def test_http_log_hygiene_and_callmebot_error_omits_query_string(caplog):
    """
    Valida E07-FR-10 + E07-INV-1 + AD-6:
    - loggers `httpx` e `httpcore` estão em `WARNING` após importar `main` e `run_cron`
    - erros `RequestError` e `HTTPStatusError` no CallMeBot NUNCA expõem `CALLMEBOT_USER` nem texto do relatório
    """
    configure_third_party_loggers()
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING

    caplog.set_level(logging.INFO)
    secret_report = "Saldo Restante: R$ 9.876,54 — COMPRA ULTRA CONFIDENCIAL"

    with respx.mock() as mock:
        mock.get("https://api.callmebot.com/text.php").mock(
            side_effect=httpx.ConnectError("connection reset")
        )
        ok_req = await send_telegram_message(secret_report)
        assert ok_req is False

    with respx.mock() as mock:
        mock.get("https://api.callmebot.com/text.php").mock(
            return_value=httpx.Response(414, text="URI Too Long")
        )
        ok_http = await send_telegram_message(secret_report)
        assert ok_http is False

    joined_logs = "\n".join(r.message for r in caplog.records)
    assert "@secret_bruno_user" not in joined_logs
    assert "9.876,54" not in joined_logs
    assert "COMPRA ULTRA CONFIDENCIAL" not in joined_logs
    assert "text=" not in joined_logs
    assert "https://api.callmebot.com/text.php" in joined_logs
