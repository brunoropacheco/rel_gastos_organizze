from datetime import date, datetime, timedelta, timezone
import logging

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel.pool import StaticPool

from src.app.core.config import settings
from src.app.db.session import get_session
from src.app.main import app
from src.app.models.transaction import Transaction
from src.app.services.intel_service import FALLBACK_LIMITS, calculate_burn_rate_velocity
from src.app.services.pluggy_client import PluggyClient
from src.app.services.sync_service import (
    get_current_cycle_month,
    month_to_invoice_datetime,
    run_sync_and_reconcile,
)

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def get_session_override():
    """Fornece sessão SQLite em memória isolada para os testes de transações."""
    with Session(engine) as session:
        yield session


client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_db():
    """Configura banco em memória, override de sessão e chave de API a cada teste."""
    SQLModel.metadata.create_all(engine)
    prev_override = app.dependency_overrides.get(get_session)
    app.dependency_overrides[get_session] = get_session_override
    old_key = getattr(settings, "webhook_api_key", None)
    settings.webhook_api_key = "testkey"
    yield
    settings.webhook_api_key = old_key
    if prev_override is not None:
        app.dependency_overrides[get_session] = prev_override
    else:
        app.dependency_overrides.pop(get_session, None)
    SQLModel.metadata.drop_all(engine)


def _prev_month(month_str: str) -> str:
    """Retorna a competência `YYYY-MM` imediatamente anterior."""
    year = int(month_str[:4])
    month = int(month_str[5:7])
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def _cycle_reference_date(cycle_month: str) -> date:
    """Retorna uma data de referência BRT dentro do ciclo `YYYY-MM` (dia 5)."""
    return date(int(cycle_month[:4]), int(cycle_month[5:7]), 5)


def _seed_tx(
    session: Session,
    *,
    external_id: str | None,
    hash_signature: str,
    description: str,
    amount_cents: int,
    tx_date: datetime,
    invoice_date: datetime | None,
    card_key: str | None = "santander_aa",
    suggested_category: str | None = "compras",
    category_name: str | None = "compras",
    review_status: str = "confirmada",
    source: str = "pluggy",
    is_projected: bool = False,
    projection_key: str | None = None,
    installment: int | None = None,
    total_installments: int | None = None,
    reviewed_at: datetime | None = None,
) -> int:
    """Insere uma transação de teste no banco e retorna seu ID."""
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


def test_transacoes_and_shared_3tab_nav_no_organizze_no_ssr_leaks():
    """
    Valida E06-FR-01 / E06-INV-1 / E06-OQ-2:
    - barra superior de 3 colunas (`Revisão` | `Transações` | `Limites`) nas 3 páginas
    - `aria-current="page"` correto em cada aba e `#pending-badge` apenas em `Revisão`
    - `/transacoes` sem dados do banco no SSR, zero URLs externas, zero 'Organizze',
      sem `.sticky-footer` e sem totalizador monetário agregado
    - `/` mantém redirecionamento 307 para `/revisao`
    """
    current_month = get_current_cycle_month()
    with Session(engine) as session:
        _seed_tx(
            session,
            external_id="tx-secret-hist",
            hash_signature="pluggy:tx-secret-hist",
            description="COMPRA HISTORICA PRIVADA 77711",
            amount_cents=77711,
            tx_date=datetime(2026, 12, 5, 14, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime(current_month),
            review_status="confirmada",
        )

    res_root = client.get("/", follow_redirects=False)
    assert res_root.status_code == 307
    assert res_root.headers["location"] == "/revisao"

    res_tx = client.get("/transacoes")
    assert res_tx.status_code == 200
    assert "text/html" in res_tx.headers["content-type"]
    tx_html = res_tx.text
    assert "organizze" not in tx_html.lower()
    assert "http://" not in tx_html
    assert "https://" not in tx_html
    assert "COMPRA HISTORICA PRIVADA 77711" not in tx_html
    assert "77711" not in tx_html
    assert "grid-template-columns: 1fr 1fr 1fr;" in tx_html
    assert 'href="/revisao"' in tx_html
    assert 'href="/transacoes" id="tab-transacoes" class="nav-tab active" aria-current="page"' in tx_html
    assert 'href="/limites"' in tx_html
    assert 'id="sticky-footer"' not in tx_html
    assert 'id="filtered-total-bar"' in tx_html
    assert 'id="filtered-total-value"' in tx_html
    assert "Total confirmado" in tx_html
    assert "font-size: 16px;" in tx_html
    assert "min-height: 44px;" in tx_html
    assert 'role="alert"' in tx_html
    assert 'aria-live="polite"' in tx_html
    assert "copiloto_api_key" in tx_html
    assert "Informe sua chave de acesso para carregar as transações" in tx_html
    assert "Carregar transações" in tx_html
    assert "Trocar chave" in tx_html
    assert "Buscar estabelecimento..." in tx_html
    assert "Todas revisadas" in tx_html
    assert "Confirmadas" in tx_html
    assert "Ignoradas" in tx_html
    assert "Limpar filtros" in tx_html
    assert "Carregar mais transações" in tx_html

    res_rev = client.get("/revisao")
    assert res_rev.status_code == 200
    assert 'href="/transacoes"' in res_rev.text
    assert 'href="/revisao" id="tab-revisao" class="nav-tab active" aria-current="page"' in res_rev.text

    res_lim = client.get("/limites")
    assert res_lim.status_code == 200
    assert 'href="/transacoes"' in res_lim.text
    assert 'href="/limites" id="tab-limites" class="nav-tab active" aria-current="page"' in res_lim.text


def test_transactions_endpoints_require_api_key():
    """Garante proteção por `X-API-Key` em `GET /api/transactions` e `PATCH /api/transactions/{id}`."""
    assert client.get("/api/transactions").status_code in (401, 403)
    assert client.get("/api/transactions", headers={"X-API-Key": "errada"}).status_code == 401

    payload = {"category_name": "saude"}
    assert client.patch("/api/transactions/1", json=payload).status_code in (401, 403)
    assert (
        client.patch("/api/transactions/1", headers={"X-API-Key": "errada"}, json=payload).status_code
        == 401
    )


def test_list_transactions_isolation_ordering_and_fallback_serialization():
    """
    Valida `GET /api/transactions`:
    - inclui apenas `pluggy` e `pluggy_projected` dos 2 cartões com status `confirmada`/`ignorada`
    - exclui `pendente`, `source="webhook"` e cartões fora do escopo
    - ordena por `date DESC, id DESC`
    - serializa UTC (`+00:00`), `amount_cents` assinado, `category_is_fallback` e sem totalizador monetário
    """
    current_month = get_current_cycle_month()
    inv_cur = month_to_invoice_datetime(current_month)
    reviewed_ts = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)

    with Session(engine) as session:
        t_proj = _seed_tx(
            session,
            external_id=None,
            projection_key="proj:santander:amazon:2/6",
            hash_signature="proj:amazon:2/6",
            description="AMAZON BR*PARCELADO 02/06",
            amount_cents=8990,
            tx_date=datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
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
        t_ignored_fallback_sugg = _seed_tx(
            session,
            external_id="tx-ign-1",
            hash_signature="pluggy:tx-ign-1",
            description="HOTEL CANCELADO",
            amount_cents=45000,
            tx_date=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="itau_azul",
            suggested_category="viagem",
            category_name=None,
            review_status="ignorada",
            reviewed_at=reviewed_ts,
        )
        t_ignored_fallback_outros = _seed_tx(
            session,
            external_id="tx-ign-2",
            hash_signature="pluggy:tx-ign-2",
            description="COBRANCA DUPLICADA",
            amount_cents=1200,
            tx_date=datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="santander_aa",
            suggested_category=None,
            category_name=None,
            review_status="ignorada",
            reviewed_at=reviewed_ts,
        )
        t_refund = _seed_tx(
            session,
            external_id="tx-ref-1",
            hash_signature="pluggy:tx-ref-1",
            description="ESTORNO BOOKING",
            amount_cents=-149000,
            tx_date=datetime(2026, 12, 5, 18, 20, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="santander_aa",
            suggested_category="viagem",
            category_name="viagem",
            review_status="confirmada",
            reviewed_at=reviewed_ts,
        )
        t_newest = _seed_tx(
            session,
            external_id="tx-new-1",
            hash_signature="pluggy:tx-new-1",
            description="UBER *TRIP",
            amount_cents=3490,
            tx_date=datetime(2026, 12, 5, 18, 20, tzinfo=timezone.utc),  # mesma data, id maior
            invoice_date=inv_cur,
            card_key="itau_azul",
            suggested_category="transp(ub+gas+vel+ccr)",
            category_name="transp(ub+gas+vel+ccr)",
            review_status="confirmada",
            reviewed_at=reviewed_ts,
        )
        # Itens que devem ser excluídos
        _seed_tx(
            session,
            external_id="tx-pend-1",
            hash_signature="pluggy:tx-pend-1",
            description="PENDENTE NA FILA",
            amount_cents=5000,
            tx_date=datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            review_status="pendente",
        )
        _seed_tx(
            session,
            external_id=None,
            hash_signature="webhook:hash-1",
            description="APPLE WALLET WEBHOOK",
            amount_cents=2500,
            tx_date=datetime(2026, 12, 6, 9, 5, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            review_status="confirmada",
            source="webhook",
        )
        _seed_tx(
            session,
            external_id="tx-other-card",
            hash_signature="pluggy:tx-other-card",
            description="CARTAO DESCONHECIDO",
            amount_cents=9900,
            tx_date=datetime(2026, 12, 6, 9, 10, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="outro_cartao",
            review_status="confirmada",
        )

    res = client.get("/api/transactions", headers={"X-API-Key": "testkey"})
    assert res.status_code == 200
    body = res.json()

    assert body["status"] == "success"
    assert body["has_any_reviewed"] is True
    assert body["total_count"] == 5
    assert body["has_more"] is False
    assert body["current_cycle_month"] == current_month
    assert body["applied_invoice_month"] == current_month
    assert body["available_invoices"] == [current_month]
    assert body["categories"] == sorted(FALLBACK_LIMITS.keys())
    assert len(body["categories"]) == 17
    assert body["cards"] == [
        {"key": "santander_aa", "label": "Santander AA"},
        {"key": "itau_azul", "label": "Itaú Azul"},
    ]
    # Total assinado do recorte em `all` soma apenas confirmadas (sem abs()):
    # 8990 (proj) - 149000 (estorno) + 3490 (uber) = -136520 (exclui ignoradas 45000 e 1200)
    assert body["total_amount_cents"] == 8990 - 149000 + 3490

    ids = [item["id"] for item in body["items"]]
    assert ids == [t_newest, t_refund, t_ignored_fallback_outros, t_ignored_fallback_sugg, t_proj]

    by_id = {item["id"]: item for item in body["items"]}
    assert by_id[t_refund]["amount_cents"] == -149000
    assert by_id[t_refund]["date"].endswith("+00:00") or by_id[t_refund]["date"].endswith("Z")
    assert by_id[t_refund]["invoice_month"] == current_month
    assert by_id[t_proj]["is_projected"] is True
    assert by_id[t_proj]["installment"] == 2
    assert by_id[t_proj]["total_installments"] == 6
    assert by_id[t_proj]["suggested_category"] == "compras"
    assert by_id[t_proj]["category_name"] == "casa"
    assert by_id[t_proj]["category_is_fallback"] is False
    assert by_id[t_ignored_fallback_sugg]["category_name"] == "viagem"
    assert by_id[t_ignored_fallback_sugg]["category_is_fallback"] is True
    assert by_id[t_ignored_fallback_outros]["category_name"] == "outros"
    assert by_id[t_ignored_fallback_outros]["category_is_fallback"] is True


def test_list_transactions_smart_default_invoice_month():
    """
    Valida padrão inteligente de fatura em BRT:
    (c) sem revisadas -> `has_any_reviewed=False`, `applied_invoice_month=None`
    (b) ciclo atual só tem pendentes, meses anteriores têm revisadas -> aplica `available_invoices[0]`
    (a) ciclo atual passa a ter revisadas -> aplica `current_cycle_month`
    """
    current_month = get_current_cycle_month()
    prev_1 = _prev_month(current_month)
    prev_2 = _prev_month(prev_1)

    # Cenário (c): apenas pendente e webhook
    with Session(engine) as session:
        _seed_tx(
            session,
            external_id="tx-p-cur",
            hash_signature="pluggy:tx-p-cur",
            description="SO PENDENTE",
            amount_cents=1000,
            tx_date=datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime(current_month),
            review_status="pendente",
        )
        _seed_tx(
            session,
            external_id=None,
            hash_signature="webhook:only",
            description="SO WEBHOOK",
            amount_cents=1000,
            tx_date=datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime(current_month),
            review_status="confirmada",
            source="webhook",
        )

    res_c = client.get("/api/transactions", headers={"X-API-Key": "testkey"})
    assert res_c.status_code == 200
    body_c = res_c.json()
    assert body_c["has_any_reviewed"] is False
    assert body_c["available_invoices"] == []
    assert body_c["applied_invoice_month"] is None
    assert body_c["items"] == []

    # Cenário (b): revisadas apenas em meses anteriores (prev_2 e prev_1)
    with Session(engine) as session:
        _seed_tx(
            session,
            external_id="tx-prev-2",
            hash_signature="pluggy:tx-prev-2",
            description="COMPRA DOIS MESES ATRAS",
            amount_cents=2000,
            tx_date=datetime(2026, 10, 5, 10, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime(prev_2),
            review_status="confirmada",
        )
        _seed_tx(
            session,
            external_id="tx-prev-1",
            hash_signature="pluggy:tx-prev-1",
            description="COMPRA MES PASSADO",
            amount_cents=3000,
            tx_date=datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime(prev_1),
            review_status="confirmada",
        )

    res_b = client.get("/api/transactions", headers={"X-API-Key": "testkey"})
    assert res_b.status_code == 200
    body_b = res_b.json()
    assert body_b["has_any_reviewed"] is True
    assert body_b["available_invoices"] == [prev_1, prev_2]
    assert body_b["applied_invoice_month"] == prev_1
    assert len(body_b["items"]) == 1
    assert body_b["items"][0]["description"] == "COMPRA MES PASSADO"

    # Cenário (a): adiciona revisada no ciclo atual
    with Session(engine) as session:
        _seed_tx(
            session,
            external_id="tx-cur-1",
            hash_signature="pluggy:tx-cur-1",
            description="COMPRA CICLO ATUAL",
            amount_cents=4000,
            tx_date=datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime(current_month),
            review_status="confirmada",
        )

    res_a = client.get("/api/transactions", headers={"X-API-Key": "testkey"})
    assert res_a.status_code == 200
    body_a = res_a.json()
    assert body_a["available_invoices"] == [current_month, prev_1, prev_2]
    assert body_a["applied_invoice_month"] == current_month
    assert len(body_a["items"]) == 1
    assert body_a["items"][0]["description"] == "COMPRA CICLO ATUAL"


def test_list_transactions_combined_filters_null_invoice_and_validation_422():
    """
    Valida filtros combináveis (`AND`), caracteres especiais `%`/`_` escapados,
    comportamento de `invoice_date IS NULL` e rejeição `422` de parâmetros inválidos.
    """
    current_month = get_current_cycle_month()
    prev_1 = _prev_month(current_month)
    inv_cur = month_to_invoice_datetime(current_month)
    inv_prev = month_to_invoice_datetime(prev_1)

    with Session(engine) as session:
        t1 = _seed_tx(
            session,
            external_id="tx-f1",
            hash_signature="pluggy:tx-f1",
            description="IFOOD *RESTAURANTE 10% OFF",
            amount_cents=6500,
            tx_date=datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="santander_aa",
            category_name="delivery",
            review_status="confirmada",
        )
        t2 = _seed_tx(
            session,
            external_id="tx-f2",
            hash_signature="pluggy:tx-f2",
            description="IFOOD_MERCADO EXPRESS",
            amount_cents=9200,
            tx_date=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="itau_azul",
            category_name="alimentacao_casa",
            review_status="ignorada",
        )
        t3 = _seed_tx(
            session,
            external_id="tx-f3",
            hash_signature="pluggy:tx-f3",
            description="IFOOD PIZZARIA",
            amount_cents=8000,
            tx_date=datetime(2026, 11, 15, 20, 0, tzinfo=timezone.utc),
            invoice_date=inv_prev,
            card_key="santander_aa",
            category_name="delivery",
            review_status="confirmada",
        )
        t_null_inv = _seed_tx(
            session,
            external_id="tx-f4",
            hash_signature="pluggy:tx-f4",
            description="SEM FATURA DEFINIDA",
            amount_cents=1500,
            tx_date=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
            invoice_date=None,
            card_key="santander_aa",
            category_name="outros",
            review_status="confirmada",
        )

    headers = {"X-API-Key": "testkey"}

    # Conjunção AND: q + card_key + category + invoice_month + review_status
    res = client.get(
        "/api/transactions",
        params={
            "q": "  ifood ",
            "card_key": "santander_aa",
            "category": "delivery",
            "invoice_month": prev_1,
            "review_status": "confirmada",
        },
        headers=headers,
    )
    assert res.status_code == 200
    assert [i["id"] for i in res.json()["items"]] == [t3]

    # Busca escapada para '%' literal (não casa com t2 nem t3)
    res_pct = client.get(
        "/api/transactions",
        params={"q": "10%", "invoice_month": "all"},
        headers=headers,
    )
    assert res_pct.status_code == 200
    assert [i["id"] for i in res_pct.json()["items"]] == [t1]

    # Busca escapada para '_' literal (casa apenas com IFOOD_MERCADO)
    res_und = client.get(
        "/api/transactions",
        params={"q": "ifood_m", "invoice_month": "all"},
        headers=headers,
    )
    assert res_und.status_code == 200
    assert [i["id"] for i in res_und.json()["items"]] == [t2]

    # Filtro review_status=ignorada (soma itens ignorados filtrados)
    res_ign = client.get(
        "/api/transactions",
        params={"review_status": "ignorada", "invoice_month": "all"},
        headers=headers,
    )
    assert res_ign.status_code == 200
    assert [i["id"] for i in res_ign.json()["items"]] == [t2]
    assert res_ign.json()["total_amount_cents"] == 9200

    # Filtro review_status=confirmada (soma apenas confirmadas do recorte)
    res_conf = client.get(
        "/api/transactions",
        params={"review_status": "confirmada", "invoice_month": "all"},
        headers=headers,
    )
    assert res_conf.status_code == 200
    assert res_conf.json()["total_amount_cents"] == 6500 + 8000 + 1500

    # invoice_date IS NULL: fora de available_invoices e YYYY-MM, acessível em invoice_month=all
    res_all = client.get("/api/transactions", params={"invoice_month": "all"}, headers=headers)
    assert res_all.status_code == 200
    body_all = res_all.json()
    assert body_all["applied_invoice_month"] is None
    assert body_all["available_invoices"] == [current_month, prev_1]
    assert t_null_inv in [i["id"] for i in body_all["items"]]
    null_item = next(i for i in body_all["items"] if i["id"] == t_null_inv)
    assert null_item["invoice_date"] is None
    assert null_item["invoice_month"] is None

    res_cur = client.get("/api/transactions", params={"invoice_month": current_month}, headers=headers)
    assert t_null_inv not in [i["id"] for i in res_cur.json()["items"]]

    # Validações 422
    invalid_queries = [
        {"category": "categoria_inexistente"},
        {"card_key": "nubank"},
        {"invoice_month": "2026-13"},
        {"invoice_month": "abc"},
        {"invoice_month": "2026-1"},
        {"invoice_month": "0001-01"},
        {"review_status": "pendente"},
        {"limit": 0},
        {"limit": 201},
        {"offset": -1},
    ]
    for params in invalid_queries:
        bad_res = client.get("/api/transactions", params=params, headers=headers)
        assert bad_res.status_code == 422, f"Esperado 422 para {params}, obtido {bad_res.status_code}"


def test_list_transactions_pagination_limit_offset():
    """Valida paginação incremental `limit`/`offset`, `total_count` e `has_more`."""
    current_month = get_current_cycle_month()
    inv_cur = month_to_invoice_datetime(current_month)
    base_dt = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)

    created_ids = []
    with Session(engine) as session:
        for idx in range(7):
            tx_id = _seed_tx(
                session,
                external_id=f"tx-page-{idx}",
                hash_signature=f"pluggy:tx-page-{idx}",
                description=f"LOJA {idx}",
                amount_cents=1000 + idx,
                tx_date=base_dt + timedelta(hours=idx),
                invoice_date=inv_cur,
                review_status="confirmada",
            )
            created_ids.append(tx_id)

    expected_desc = list(reversed(created_ids))
    expected_full_total = sum(1000 + idx for idx in range(7))
    headers = {"X-API-Key": "testkey"}

    p1 = client.get("/api/transactions", params={"limit": 3, "offset": 0}, headers=headers).json()
    assert p1["total_count"] == 7
    assert p1["total_amount_cents"] == expected_full_total
    assert p1["has_more"] is True
    assert [i["id"] for i in p1["items"]] == expected_desc[0:3]

    p2 = client.get("/api/transactions", params={"limit": 3, "offset": 3}, headers=headers).json()
    assert p2["total_count"] == 7
    assert p2["total_amount_cents"] == expected_full_total
    assert p2["has_more"] is True
    assert [i["id"] for i in p2["items"]] == expected_desc[3:6]

    p3 = client.get("/api/transactions", params={"limit": 3, "offset": 6}, headers=headers).json()
    assert p3["total_count"] == 7
    assert p3["total_amount_cents"] == expected_full_total
    assert p3["has_more"] is False
    assert [i["id"] for i in p3["items"]] == expected_desc[6:7]


def test_patch_transaction_category_and_status_transitions():
    """
    Valida `PATCH /api/transactions/{id}` (E06-FR-05, E06-FR-06, E06-INV-3):
    - troca de categoria em confirmada e ignorada preserva `suggested_category` e campos estruturais
    - transição `confirmada -> ignorada` e `ignorada -> confirmada`
    - restauração de item ignorado com `category_name=None` exige categoria válida (`422` se omitida)
    """
    current_month = get_current_cycle_month()
    inv_cur = month_to_invoice_datetime(current_month)
    initial_reviewed = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)

    with Session(engine) as session:
        t_conf = _seed_tx(
            session,
            external_id="tx-edit-1",
            hash_signature="pluggy:tx-edit-1",
            description="CARREFOUR BAIRRO",
            amount_cents=18450,
            tx_date=datetime(2026, 12, 4, 14, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="santander_aa",
            suggested_category="compras",
            category_name="compras",
            review_status="confirmada",
            installment=1,
            total_installments=3,
            reviewed_at=initial_reviewed,
        )
        t_ign_no_cat = _seed_tx(
            session,
            external_id="tx-edit-2",
            hash_signature="pluggy:tx-edit-2",
            description="ESTORNO LOJA",
            amount_cents=-5500,
            tx_date=datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="itau_azul",
            suggested_category="beleza",
            category_name=None,
            review_status="ignorada",
            reviewed_at=initial_reviewed,
        )

    headers = {"X-API-Key": "testkey"}

    # 1. Troca de categoria em item confirmada
    res_cat = client.patch(
        f"/api/transactions/{t_conf}",
        json={"category_name": "alimentacao_casa"},
        headers=headers,
    )
    assert res_cat.status_code == 200
    body_cat = res_cat.json()
    assert body_cat["status"] == "success"
    assert body_cat["changed"] is True
    assert body_cat["item"]["category_name"] == "alimentacao_casa"
    assert body_cat["item"]["suggested_category"] == "compras"
    assert body_cat["item"]["review_status"] == "confirmada"
    assert body_cat["item"]["description"] == "CARREFOUR BAIRRO"
    assert body_cat["item"]["amount_cents"] == 18450
    assert body_cat["item"]["installment"] == 1
    assert body_cat["item"]["total_installments"] == 3
    assert datetime.fromisoformat(body_cat["item"]["reviewed_at"]) > initial_reviewed

    # 2. Transição confirmada -> ignorada
    res_ign = client.patch(
        f"/api/transactions/{t_conf}",
        json={"review_status": "ignorada"},
        headers=headers,
    )
    assert res_ign.status_code == 200
    assert res_ign.json()["changed"] is True
    assert res_ign.json()["item"]["review_status"] == "ignorada"
    assert res_ign.json()["item"]["category_name"] == "alimentacao_casa"
    assert res_ign.json()["item"]["suggested_category"] == "compras"

    # 3. Troca de categoria em item ignorada (mantendo ignorada)
    res_ign_cat = client.patch(
        f"/api/transactions/{t_conf}",
        json={"category_name": "casa"},
        headers=headers,
    )
    assert res_ign_cat.status_code == 200
    assert res_ign_cat.json()["changed"] is True
    assert res_ign_cat.json()["item"]["review_status"] == "ignorada"
    assert res_ign_cat.json()["item"]["category_name"] == "casa"

    # 4. Restaurar item ignorado sem category_name salvo sem enviar categoria -> 422
    res_fail_restore = client.patch(
        f"/api/transactions/{t_ign_no_cat}",
        json={"review_status": "confirmada"},
        headers=headers,
    )
    assert res_fail_restore.status_code == 422

    # 5. Restaurar item ignorado informando categoria válida -> 200
    res_restore = client.patch(
        f"/api/transactions/{t_ign_no_cat}",
        json={"review_status": "confirmada", "category_name": "saude"},
        headers=headers,
    )
    assert res_restore.status_code == 200
    body_restore = res_restore.json()
    assert body_restore["changed"] is True
    assert body_restore["item"]["review_status"] == "confirmada"
    assert body_restore["item"]["category_name"] == "saude"
    assert body_restore["item"]["category_is_fallback"] is False
    assert body_restore["item"]["suggested_category"] == "beleza"


def test_patch_transaction_domain_guards_validation_and_idempotency(caplog):
    """
    Valida proteções de domínio (`404`/`409`/`422`) e idempotência (`changed=False`,
    `reviewed_at` preservado e zero log emitido).
    """
    caplog.set_level(logging.INFO, logger="src.app.api.transactions")
    current_month = get_current_cycle_month()
    inv_cur = month_to_invoice_datetime(current_month)
    fixed_reviewed = datetime(2026, 12, 2, 11, 30, 0, tzinfo=timezone.utc)

    with Session(engine) as session:
        t_conf = _seed_tx(
            session,
            external_id="tx-idem",
            hash_signature="pluggy:tx-idem",
            description="ACADEMIA SMARTFIT",
            amount_cents=12990,
            tx_date=datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            suggested_category="esporte",
            category_name="esporte",
            review_status="confirmada",
            reviewed_at=fixed_reviewed,
        )
        t_pend = _seed_tx(
            session,
            external_id="tx-pend",
            hash_signature="pluggy:tx-pend",
            description="AINDA PENDENTE",
            amount_cents=5000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            review_status="pendente",
        )
        t_webhook = _seed_tx(
            session,
            external_id=None,
            hash_signature="webhook:guard-1",
            description="REGISTRO WEBHOOK",
            amount_cents=3500,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            review_status="confirmada",
            source="webhook",
        )

    headers = {"X-API-Key": "testkey"}

    # 422 validações de entrada e extra="forbid"
    assert client.patch("/api/transactions/0", json={"category_name": "saude"}, headers=headers).status_code == 422
    assert client.patch(f"/api/transactions/{t_conf}", json={}, headers=headers).status_code == 422
    assert (
        client.patch(
            f"/api/transactions/{t_conf}",
            json={"category_name": "nao_existe"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/transactions/{t_conf}",
            json={"review_status": "pendente"},
            headers=headers,
        ).status_code
        == 422
    )
    for forbidden_payload in (
        {"category_name": "saude", "amount_cents": 1},
        {"category_name": "saude", "description": "HACK"},
        {"category_name": "saude", "suggested_category": "saude"},
    ):
        assert (
            client.patch(
                f"/api/transactions/{t_conf}",
                json=forbidden_payload,
                headers=headers,
            ).status_code
            == 422
        )

    # 404 inexistente e webhook
    assert client.patch("/api/transactions/999999", json={"category_name": "saude"}, headers=headers).status_code == 404
    assert client.patch(f"/api/transactions/{t_webhook}", json={"category_name": "saude"}, headers=headers).status_code == 404

    # 409 item ainda pendente
    res_409 = client.patch(
        f"/api/transactions/{t_pend}",
        json={"category_name": "saude"},
        headers=headers,
    )
    assert res_409.status_code == 409
    assert "Revisão" in res_409.json()["detail"]

    # Idempotência: mesmo status e mesma categoria -> changed=False, reviewed_at intacto, sem log
    caplog.clear()
    res_idem = client.patch(
        f"/api/transactions/{t_conf}",
        json={"category_name": "esporte", "review_status": "confirmada"},
        headers=headers,
    )
    assert res_idem.status_code == 200
    body_idem = res_idem.json()
    assert body_idem["changed"] is False
    assert datetime.fromisoformat(body_idem["item"]["reviewed_at"]) == fixed_reviewed
    assert not any("transaction_retroactive_edit" in rec.message for rec in caplog.records)


def test_patch_transaction_telemetry_and_db_error_rollback_with_redaction(caplog, monkeypatch):
    """
    Valida telemetria `E06-M1` (`transaction_retroactive_edit` sem descrição/valor/segredos)
    e rollback + redação de segredos em falha `SQLAlchemyError` (`HTTP 500`).
    """
    caplog.set_level(logging.INFO, logger="src.app.api.transactions")
    current_month = get_current_cycle_month()
    inv_cur = month_to_invoice_datetime(current_month)

    with Session(engine) as session:
        t_id = _seed_tx(
            session,
            external_id="tx-tel-1",
            hash_signature="pluggy:tx-tel-1",
            description="ESTABELECIMENTO CONFIDENCIAL XYZ",
            amount_cents=43210,
            tx_date=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="santander_aa",
            suggested_category="compras",
            category_name="compras",
            review_status="confirmada",
            is_projected=False,
        )

    headers = {"X-API-Key": "testkey"}
    caplog.clear()
    res = client.patch(
        f"/api/transactions/{t_id}",
        json={"category_name": "casa"},
        headers=headers,
    )
    assert res.status_code == 200

    edit_logs = [rec.message for rec in caplog.records if "transaction_retroactive_edit " in rec.message]
    assert len(edit_logs) == 1
    log_line = edit_logs[0]
    assert f"tx_id={t_id}" in log_line
    assert "card_key=santander_aa" in log_line
    assert f"invoice_month={current_month}" in log_line
    assert "old_status=confirmada" in log_line
    assert "new_status=confirmada" in log_line
    assert "category_changed=true" in log_line
    assert "old_category=compras" in log_line
    assert "new_category=casa" in log_line
    assert "is_projected=false" in log_line
    assert "ESTABELECIMENTO CONFIDENCIAL XYZ" not in log_line
    assert "43210" not in log_line
    assert "testkey" not in log_line

    # Simula erro de banco contendo segredo configurado
    monkeypatch.setattr(settings, "pluggy_client_secret", "super-secret-pluggy-999")
    caplog.clear()

    def failing_commit(self):
        raise OperationalError(
            "DB failed with secret super-secret-pluggy-999 and key testkey",
            params=None,
            orig=None,
        )

    monkeypatch.setattr(Session, "commit", failing_commit)
    res_500 = client.patch(
        f"/api/transactions/{t_id}",
        json={"review_status": "ignorada"},
        headers=headers,
    )
    assert res_500.status_code == 500
    assert "super-secret-pluggy-999" not in res_500.text
    assert "testkey" not in res_500.text

    err_logs = "\n".join(rec.message for rec in caplog.records)
    assert "[REDACTED]" in err_logs
    assert "super-secret-pluggy-999" not in err_logs
    assert "testkey" not in err_logs

    # Confirma rollback: estado anterior (`confirmada`, `casa`) preservado
    with Session(engine) as session:
        persisted = session.get(Transaction, t_id)
        assert persisted is not None
        assert persisted.review_status == "confirmada"
        assert persisted.category_name == "casa"


@pytest.mark.asyncio
async def test_patch_transaction_immediate_burn_rate_reflection_with_signed_refunds(tmp_path):
    """
    Teste integrado (`E06-FR-07`, `E06-M2`, `AD-6`):
    Valida que edições via `PATCH /api/transactions/{id}` refletem imediatamente em
    `intel_service.calculate_burn_rate_velocity()` preservando centavos assinados sem `abs()`,
    e que edições em faturas passadas não alteram o ciclo atual.
    """
    db_file = tmp_path / "burn_rate_e06.db"
    sync_eng = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    async_eng = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    SQLModel.metadata.create_all(sync_eng)

    def _local_session_override():
        with Session(sync_eng) as session:
            yield session

    prev_override = app.dependency_overrides.get(get_session)
    app.dependency_overrides[get_session] = _local_session_override

    current_month = get_current_cycle_month()
    prev_month = _prev_month(current_month)
    ref_date = _cycle_reference_date(current_month)
    inv_cur = month_to_invoice_datetime(current_month)
    inv_prev = month_to_invoice_datetime(prev_month)
    headers = {"X-API-Key": "testkey"}

    try:
        with Session(sync_eng) as session:
            t_buy = _seed_tx(
                session,
                external_id="tx-br-buy",
                hash_signature="pluggy:tx-br-buy",
                description="MERCADO",
                amount_cents=50000,
                tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
                invoice_date=inv_cur,
                category_name="compras",
                suggested_category="compras",
                review_status="confirmada",
            )
            t_refund = _seed_tx(
                session,
                external_id="tx-br-refund",
                hash_signature="pluggy:tx-br-refund",
                description="ESTORNO MERCADO",
                amount_cents=-15000,
                tx_date=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
                invoice_date=inv_cur,
                category_name="compras",
                suggested_category="compras",
                review_status="confirmada",
            )
            t_past = _seed_tx(
                session,
                external_id="tx-br-past",
                hash_signature="pluggy:tx-br-past",
                description="FATURA PASSADA",
                amount_cents=90000,
                tx_date=datetime(2026, 11, 4, 10, 0, tzinfo=timezone.utc),
                invoice_date=inv_prev,
                category_name="compras",
                suggested_category="compras",
                review_status="confirmada",
            )

        async def _calc():
            async with AsyncSession(async_eng) as async_session:
                return await calculate_burn_rate_velocity(async_session, reference_date=ref_date)

        # Inicial: 50000 - 15000 = 35000 em compras
        br0 = await _calc()
        assert br0["total_spent_cents"] == 35000
        assert br0["categories_data"]["compras"]["spent_cents"] == 35000

        # (a) Troca categoria da compra para alimentacao_casa
        assert client.patch(f"/api/transactions/{t_buy}", json={"category_name": "alimentacao_casa"}, headers=headers).status_code == 200
        br1 = await _calc()
        assert br1["total_spent_cents"] == 35000
        assert br1["categories_data"]["alimentacao_casa"]["spent_cents"] == 50000
        assert br1["categories_data"]["compras"]["spent_cents"] == -15000

        # (b) Ignora a compra (confirmada -> ignorada)
        assert client.patch(f"/api/transactions/{t_buy}", json={"review_status": "ignorada"}, headers=headers).status_code == 200
        br2 = await _calc()
        assert br2["total_spent_cents"] == -15000
        assert br2["categories_data"]["alimentacao_casa"]["spent_cents"] == 0

        # (c) Restaura a compra (ignorada -> confirmada)
        assert client.patch(
            f"/api/transactions/{t_buy}",
            json={"review_status": "confirmada", "category_name": "alimentacao_casa"},
            headers=headers,
        ).status_code == 200
        br3 = await _calc()
        assert br3["total_spent_cents"] == 35000
        assert br3["categories_data"]["alimentacao_casa"]["spent_cents"] == 50000

        # (d) Reclassifica estorno negativo para alimentacao_casa (abate a categoria)
        assert client.patch(f"/api/transactions/{t_refund}", json={"category_name": "alimentacao_casa"}, headers=headers).status_code == 200
        br4 = await _calc()
        assert br4["total_spent_cents"] == 35000
        assert br4["categories_data"]["alimentacao_casa"]["spent_cents"] == 35000
        assert br4["categories_data"]["compras"]["spent_cents"] == 0

        # Ignora estorno negativo -> deixa de abater (+15000 no total)
        assert client.patch(f"/api/transactions/{t_refund}", json={"review_status": "ignorada"}, headers=headers).status_code == 200
        br5 = await _calc()
        assert br5["total_spent_cents"] == 50000
        assert br5["categories_data"]["alimentacao_casa"]["spent_cents"] == 50000

        # (e) Editar fatura passada persiste no banco mas não altera o burn-rate do ciclo atual
        res_past = client.patch(f"/api/transactions/{t_past}", json={"category_name": "viagem"}, headers=headers)
        assert res_past.status_code == 200
        assert res_past.json()["item"]["category_name"] == "viagem"
        br6 = await _calc()
        assert br6["total_spent_cents"] == 50000
        assert br6["categories_data"]["viagem"]["spent_cents"] == 0
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_session] = prev_override
        else:
            app.dependency_overrides.pop(get_session, None)
        await async_eng.dispose()
        sync_eng.dispose()


@pytest.mark.asyncio
async def test_patch_transaction_preserved_across_pluggy_resync_and_projection_promotion(monkeypatch):
    """
    Teste integrado (`E06-FR-07`, `E06-M2`, `AD-6`):
    Valida que após editar categoria/status via `PATCH /api/transactions/{id}` em:
    - uma transação real Santander AA (`external_id`)
    - uma parcela projetada Santander AA (`is_projected=True`, `projection_key`)
    novos re-syncs do Meu Pluggy e a promoção in-place da parcela no fechamento
    preservam 100% de `category_name`, `review_status`, `reviewed_at` e `suggested_category`
    sem duplicar registros.
    """
    monkeypatch.setattr(settings, "pluggy_client_id", "test-cid")
    monkeypatch.setattr(settings, "pluggy_client_secret", "ultra-secret-pluggy")
    monkeypatch.setattr(settings, "pluggy_item_id_santander", "item-santander")
    monkeypatch.setattr(settings, "pluggy_item_id_itau", "item-itau")
    monkeypatch.setattr(settings, "pluggy_account_id_santander", None)
    monkeypatch.setattr(settings, "pluggy_account_id_itau", None)
    monkeypatch.setattr(settings, "pluggy_api_base_url", "https://api.pluggy.ai")

    ref_date = date(2026, 12, 5)
    inv_dec = month_to_invoice_datetime("2026-12")
    inv_nov = month_to_invoice_datetime("2026-11")
    headers = {"X-API-Key": "testkey"}

    with Session(engine) as session:
        # Parcela 1/3 fechada em novembro (base para projeção da 2/3 em dezembro)
        _seed_tx(
            session,
            external_id="tx-san-p1",
            hash_signature="pluggy:tx-san-p1",
            description="LOJA PARCELADA 01/03",
            amount_cents=10000,
            tx_date=datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_nov,
            card_key="santander_aa",
            suggested_category="compras",
            category_name="compras",
            review_status="confirmada",
            installment=1,
            total_installments=3,
        )
        t_real = _seed_tx(
            session,
            external_id="tx-san-real",
            hash_signature="pluggy:tx-san-real",
            description="MERCADO REAL",
            amount_cents=22000,
            tx_date=datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            card_key="santander_aa",
            suggested_category="compras",
            category_name="compras",
            review_status="confirmada",
        )
        t_proj = _seed_tx(
            session,
            external_id=None,
            projection_key="santander_aa|tx-san-p1|2/3|2026-12",
            hash_signature="projected:santander_aa|tx-san-p1|2/3|2026-12",
            description="LOJA PARCELADA 2/3",
            amount_cents=10000,
            tx_date=datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_dec,
            card_key="santander_aa",
            suggested_category="compras",
            category_name="compras",
            review_status="confirmada",
            source="pluggy_projected",
            is_projected=True,
            installment=2,
            total_installments=3,
        )

    # Edições retroativas via PATCH: recategoriza real e ignora + recategoriza projetada
    res_real = client.patch(
        f"/api/transactions/{t_real}",
        json={"category_name": "alimentacao_casa"},
        headers=headers,
    )
    assert res_real.status_code == 200
    real_reviewed_at = datetime.fromisoformat(res_real.json()["item"]["reviewed_at"])

    res_proj = client.patch(
        f"/api/transactions/{t_proj}",
        json={"category_name": "casa", "review_status": "ignorada"},
        headers=headers,
    )
    assert res_proj.status_code == 200
    proj_reviewed_at = datetime.fromisoformat(res_proj.json()["item"]["reviewed_at"])

    def _mock_accounts(mock: respx.MockRouter):
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "k"}))
        mock.get("/accounts", params={"itemId": "item-santander", "type": "CREDIT"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "acc-san", "name": "AADVANTAGE", "number": "7444"}]},
            )
        )
        mock.get("/accounts", params={"itemId": "item-itau", "type": "CREDIT"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "acc-itau", "name": "AZUL", "number": "0185"}]},
            )
        )
        mock.get("/bills", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": []})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-itau"}).mock(
            return_value=httpx.Response(200, json={"results": [], "totalPages": 1})
        )

    # 1. Re-sync enquanto parcela 2/3 ainda não chegou (fatura aberta)
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_accounts(mock)
        mock.get("/bills", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "bill-nov", "dueDate": "2026-11-10T00:00:00.000Z"}]},
            )
        )
        mock.get("/v2/transactions", params={"accountId": "acc-san"}).mock(
            return_value=httpx.Response(
                200,
                json={
                    "totalPages": 1,
                    "results": [
                        {
                            "id": "tx-san-p1",
                            "description": "LOJA PARCELADA 01/03",
                            "amount": 100.0,
                            "date": "2026-11-02T10:00:00.000Z",
                            "status": "POSTED",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-nov",
                                "installmentNumber": 1,
                                "totalInstallments": 3,
                            },
                        },
                        {
                            "id": "tx-san-real",
                            "description": "MERCADO REAL",
                            "amount": 220.0,
                            "date": "2026-12-03T14:00:00.000Z",
                            "status": "PENDING",
                            "category": "Shopping",
                            "creditCardMetadata": {},
                        },
                    ],
                },
            )
        )

        with Session(engine) as session:
            async with PluggyClient(
                client_id="test-cid",
                client_secret="ultra-secret-pluggy",
                base_url="https://api.pluggy.ai",
            ) as pluggy:
                await run_sync_and_reconcile(
                    session,
                    client=pluggy,
                    reference_date=ref_date,
                    emit_summary_log=False,
                )

    with Session(engine) as session:
        tx_real_db = session.get(Transaction, t_real)
        tx_proj_db = session.get(Transaction, t_proj)
        assert tx_real_db.category_name == "alimentacao_casa"
        assert tx_real_db.suggested_category == "compras"
        assert tx_real_db.review_status == "confirmada"
        assert tx_real_db.reviewed_at.replace(tzinfo=timezone.utc) == real_reviewed_at

        assert tx_proj_db.category_name == "casa"
        assert tx_proj_db.suggested_category == "compras"
        assert tx_proj_db.review_status == "ignorada"
        assert tx_proj_db.is_projected is True
        assert tx_proj_db.reviewed_at.replace(tzinfo=timezone.utc) == proj_reviewed_at

        all_p2 = session.exec(
            select(Transaction).where(Transaction.installment == 2, Transaction.total_installments == 3)
        ).all()
        assert len(all_p2) == 1

    # 2. Fechamento da fatura de dezembro: parcela 2/3 real chega e promove projeção in-place
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        _mock_accounts(mock)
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
                    "totalPages": 1,
                    "results": [
                        {
                            "id": "tx-san-p2-real",
                            "description": "LOJA PARCELADA 02/03",
                            "amount": 100.0,
                            "date": "2026-12-04T10:00:00.000Z",
                            "status": "POSTED",
                            "category": "Shopping",
                            "creditCardMetadata": {
                                "billId": "bill-dec",
                                "installmentNumber": 2,
                                "totalInstallments": 3,
                            },
                        },
                        {
                            "id": "tx-san-real",
                            "description": "MERCADO REAL",
                            "amount": 220.0,
                            "date": "2026-12-03T14:00:00.000Z",
                            "status": "POSTED",
                            "category": "Shopping",
                            "creditCardMetadata": {"billId": "bill-dec"},
                        },
                    ],
                },
            )
        )

        with Session(engine) as session:
            async with PluggyClient(
                client_id="test-cid",
                client_secret="ultra-secret-pluggy",
                base_url="https://api.pluggy.ai",
            ) as pluggy:
                summary = await run_sync_and_reconcile(
                    session,
                    client=pluggy,
                    reference_date=ref_date,
                    emit_summary_log=False,
                )
                # Reconcilia a transação real existente + promove in-place a projeção 2/3
                assert summary.reconciled == 2
                # Como a 2/3 foi ignorada, a projeção da próxima parcela (3/3) nasce pendente
                assert summary.projected_pending == 1
                assert summary.projected_confirmed == 0

    with Session(engine) as session:
        tx_promoted = session.get(Transaction, t_proj)
        assert tx_promoted is not None
        assert tx_promoted.external_id == "tx-san-p2-real"
        assert tx_promoted.source == "pluggy"
        assert tx_promoted.is_projected is False
        assert tx_promoted.projection_key is None
        assert tx_promoted.category_name == "casa"
        assert tx_promoted.suggested_category == "compras"
        assert tx_promoted.review_status == "ignorada"
        assert tx_promoted.reviewed_at.replace(tzinfo=timezone.utc) == proj_reviewed_at

        all_p2_after = session.exec(
            select(Transaction).where(Transaction.installment == 2, Transaction.total_installments == 3)
        ).all()
        assert len(all_p2_after) == 1
