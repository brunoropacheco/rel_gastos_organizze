from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from src.app.core.config import settings
from src.app.db.session import get_session
from src.app.main import app
from src.app.models.transaction import Transaction
from src.app.services.intel_service import FALLBACK_LIMITS
from src.app.services.sync_service import add_one_month, get_current_cycle_month, month_to_invoice_datetime

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def get_session_override():
    """Fornece sessão SQLite em memória isolada para os testes de revisão."""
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
    category_name: str | None = None,
    review_status: str = "pendente",
    source: str = "pluggy",
    is_projected: bool = False,
    installment: int | None = None,
    total_installments: int | None = None,
) -> Transaction:
    """Insere uma transação de teste no banco SQLite em memória."""
    tx = Transaction(
        description=description,
        amount_cents=amount_cents,
        date=tx_date,
        invoice_date=invoice_date,
        hash_signature=hash_signature,
        external_id=external_id,
        card_key=card_key,
        suggested_category=suggested_category,
        category_name=category_name or suggested_category,
        review_status=review_status,
        source=source,
        is_projected=is_projected,
        installment=installment,
        total_installments=total_installments,
    )
    session.add(tx)
    session.commit()
    session.refresh(tx)
    return int(tx.id)


def test_root_redirects_to_revisao_307():
    """Garante redirecionamento HTTP 307 de `/` para `/revisao`."""
    res = client.get("/", follow_redirects=False)
    assert res.status_code == 307
    assert res.headers["location"] == "/revisao"


def test_revisao_and_limites_html_unified_no_organizze_no_ssr_leaks():
    """
    Verifica:
    - zero menções a 'Organizze' em `/revisao` e `/limites`
    - zero CDNs/URLs externas no HTML
    - nenhuma transação embutida no HTML de `/revisao` mesmo com itens no banco
    - elementos mobile-first, estado de desbloqueio e persistência compartilhada em localStorage
    """
    current_month = get_current_cycle_month()
    with Session(engine) as session:
        _seed_tx(
            session,
            external_id="secret-tx-1",
            hash_signature="pluggy:secret-tx-1",
            description="COMPRA ULTRA PRIVADA 98765",
            amount_cents=98765,
            tx_date=datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc),
            invoice_date=month_to_invoice_datetime(current_month),
        )

    res_rev = client.get("/revisao")
    assert res_rev.status_code == 200
    assert "text/html" in res_rev.headers["content-type"]
    rev_html = res_rev.text
    assert "organizze" not in rev_html.lower()
    assert "http://" not in rev_html
    assert "https://" not in rev_html
    assert "COMPRA ULTRA PRIVADA 98765" not in rev_html
    assert "Informe sua chave de acesso para carregar a fila" in rev_html
    assert "Lembrar neste aparelho" in rev_html
    assert "Carregar fila" in rev_html
    assert 'href="/revisao"' in rev_html
    assert 'href="/limites"' in rev_html
    assert "font-size: 16px;" in rev_html
    assert "min-height: 44px;" in rev_html
    assert 'role="alert"' in rev_html
    assert "copiloto_api_key" in rev_html

    res_lim = client.get("/limites")
    assert res_lim.status_code == 200
    lim_html = res_lim.text
    assert "organizze" not in lim_html.lower()
    assert "http://" not in lim_html
    assert "https://" not in lim_html
    assert 'href="/revisao"' in lim_html
    assert 'href="/limites"' in lim_html
    assert "Lembrar neste aparelho" in lim_html
    assert "inputMode = 'decimal'" in lim_html
    assert "Valor inválido em" in lim_html
    assert "copiloto_api_key" in lim_html


def test_reviews_endpoints_require_api_key():
    """Garante proteção por X-API-Key na leitura e na mutação em lote."""
    assert client.get("/api/reviews/pending").status_code in (401, 403)
    assert client.get("/api/reviews/pending", headers={"X-API-Key": "errada"}).status_code == 401

    payload = {"decisions": [{"id": 1, "action": "ignore"}]}
    assert client.post("/api/reviews/batch", json=payload).status_code in (401, 403)
    assert (
        client.post("/api/reviews/batch", headers={"X-API-Key": "errada"}, json=payload).status_code
        == 401
    )


def test_list_pending_reviews_filters_sources_cycles_status_and_orders():
    """
    Valida GET /api/reviews/pending:
    - inclui apenas pluggy/pluggy_projected com review_status='pendente' do ciclo atual e futuro
    - exclui confirmadas, ignoradas, históricas de ciclo anterior e registros webhook
    - ordena por date DESC, id DESC e retorna 17 categorias em ordem alfabética
    """
    current_month = get_current_cycle_month()
    next_month = add_one_month(current_month)
    prev_month = _prev_month(current_month)

    inv_cur = month_to_invoice_datetime(current_month)
    inv_next = month_to_invoice_datetime(next_month)
    inv_prev = month_to_invoice_datetime(prev_month)

    with Session(engine) as session:
        t_oldest = _seed_tx(
            session,
            external_id="tx-itau-fut",
            hash_signature="pluggy:tx-itau-fut",
            description="LEROY MERLIN 04/04",
            amount_cents=28559,
            tx_date=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_next,
            card_key="itau_azul",
            suggested_category="casa",
            installment=4,
            total_installments=4,
        )
        t_proj = _seed_tx(
            session,
            external_id=None,
            hash_signature="proj:hash-1",
            description="LOJA X 03/04",
            amount_cents=10000,
            tx_date=datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="santander_aa",
            suggested_category="compras",
            source="pluggy_projected",
            is_projected=True,
            installment=3,
            total_installments=4,
        )
        t_refund = _seed_tx(
            session,
            external_id="tx-refund",
            hash_signature="pluggy:tx-refund",
            description="BOOKING.COM",
            amount_cents=-149000,
            tx_date=datetime(2026, 12, 3, 18, 20, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            card_key="santander_aa",
            suggested_category="viagem",
        )
        t_newest = _seed_tx(
            session,
            external_id="tx-newest",
            hash_signature="pluggy:tx-newest",
            description="UBER TRIP",
            amount_cents=3490,
            tx_date=datetime(2026, 12, 3, 18, 20, tzinfo=timezone.utc),  # mesma data, id maior
            invoice_date=inv_cur,
            card_key="santander_aa",
            suggested_category="transp(ub+gas+vel+ccr)",
        )
        # Excluídos da fila:
        _seed_tx(
            session,
            external_id="tx-confirmed",
            hash_signature="pluggy:tx-confirmed",
            description="JA CONFIRMADA",
            amount_cents=5000,
            tx_date=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            review_status="confirmada",
        )
        _seed_tx(
            session,
            external_id="tx-ignored",
            hash_signature="pluggy:tx-ignored",
            description="JA IGNORADA",
            amount_cents=5000,
            tx_date=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            review_status="ignorada",
        )
        _seed_tx(
            session,
            external_id="tx-hist",
            hash_signature="pluggy:tx-hist",
            description="CICLO PASSADO",
            amount_cents=5000,
            tx_date=datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_prev,
            review_status="pendente",
        )
        _seed_tx(
            session,
            external_id=None,
            hash_signature="webhook:hash-1",
            description="APPLE WALLET WEBHOOK",
            amount_cents=2500,
            tx_date=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            source="webhook",
            review_status="pendente",
        )

    res = client.get("/api/reviews/pending", headers={"X-API-Key": "testkey"})
    assert res.status_code == 200
    data = res.json()

    assert data["status"] == "success"
    assert data["pending_count"] == 4
    assert data["categories"] == sorted(FALLBACK_LIMITS.keys())
    assert len(data["categories"]) == 17

    returned_ids = [item["id"] for item in data["items"]]
    assert returned_ids == [t_newest, t_refund, t_proj, t_oldest]

    assert data["items"][0]["card_label"] == "Santander AA"
    assert data["items"][1]["amount_cents"] == -149000
    assert data["items"][2]["is_projected"] is True
    assert data["items"][3]["card_label"] == "Itaú Azul"
    assert data["items"][3]["installment"] == 4
    assert data["items"][3]["total_installments"] == 4


def test_review_batch_atomic_preserves_suggested_category_and_is_idempotent():
    """
    Valida envio em lote atômico, auditoria imutável de `suggested_category`,
    gravação de `reviewed_at` e idempotência em reenvio idêntico.
    """
    inv_cur = month_to_invoice_datetime(get_current_cycle_month())
    with Session(engine) as session:
        t1 = _seed_tx(
            session,
            external_id="b-1",
            hash_signature="pluggy:b-1",
            description="MERCADO",
            amount_cents=12000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            suggested_category="alimentacao_casa",
        )
        t2 = _seed_tx(
            session,
            external_id="b-2",
            hash_signature="pluggy:b-2",
            description="LOJA GENERICA",
            amount_cents=8500,
            tx_date=datetime(2026, 12, 3, 11, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            suggested_category="outros",
        )
        t3 = _seed_tx(
            session,
            external_id="b-3",
            hash_signature="pluggy:b-3",
            description="LANCAMENTO DUVIDOSO",
            amount_cents=5000,
            tx_date=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            suggested_category="compras",
        )

    payload = {
        "decisions": [
            {"id": t1, "action": "confirm", "category_name": "alimentacao_casa"},
            {"id": t2, "action": "confirm", "category_name": "casa"},
            {"id": t3, "action": "ignore"},
        ]
    }
    res1 = client.post("/api/reviews/batch", headers={"X-API-Key": "testkey"}, json=payload)
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1 == {
        "status": "success",
        "processed": 3,
        "confirmed": 2,
        "ignored": 1,
        "changed_category": 1,
        "remaining_pending": 0,
    }

    with Session(engine) as session:
        db_t1 = session.get(Transaction, t1)
        db_t2 = session.get(Transaction, t2)
        db_t3 = session.get(Transaction, t3)

        assert db_t1.review_status == "confirmada"
        assert db_t1.category_name == "alimentacao_casa"
        assert db_t1.suggested_category == "alimentacao_casa"
        assert db_t1.reviewed_at is not None

        assert db_t2.review_status == "confirmada"
        assert db_t2.category_name == "casa"
        assert db_t2.suggested_category == "outros"  # Imutável para E05-M2!
        assert db_t2.reviewed_at is not None

        assert db_t3.review_status == "ignorada"
        assert db_t3.suggested_category == "compras"
        assert db_t3.reviewed_at is not None
        first_reviewed_at = db_t2.reviewed_at

    # Reenvio idêntico (duplo clique) deve retornar 200 OK sem erro nem alteração
    res2 = client.post("/api/reviews/batch", headers={"X-API-Key": "testkey"}, json=payload)
    assert res2.status_code == 200
    assert res2.json()["processed"] == 3
    assert res2.json()["remaining_pending"] == 0

    with Session(engine) as session:
        assert session.get(Transaction, t2).reviewed_at == first_reviewed_at


def test_review_batch_validation_422_404_409_and_rollback_atomicity(monkeypatch):
    """
    Valida todos os cenários de rejeição sem gravação parcial:
    - 422: lista vazia, IDs duplicados, categoria inválida ou ausente em confirm
    - 404: ID inexistente ou transação de origem webhook (com rollback do lote inteiro)
    - 409: tentativa conflitante em item já confirmado ou ignorado (com rollback do lote inteiro)
    - 500: falha de commit no banco
    """
    inv_cur = month_to_invoice_datetime(get_current_cycle_month())
    with Session(engine) as session:
        t_pend = _seed_tx(
            session,
            external_id="err-pend",
            hash_signature="pluggy:err-pend",
            description="PENDENTE 1",
            amount_cents=4000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            suggested_category="compras",
        )
        t_webhook = _seed_tx(
            session,
            external_id=None,
            hash_signature="webhook:err-wh",
            description="WEBHOOK",
            amount_cents=3000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            source="webhook",
        )
        t_conf = _seed_tx(
            session,
            external_id="err-conf",
            hash_signature="pluggy:err-conf",
            description="JA CONFIRMADA",
            amount_cents=6000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            suggested_category="viagem",
            category_name="viagem",
            review_status="confirmada",
        )
        t_ign = _seed_tx(
            session,
            external_id="err-ign",
            hash_signature="pluggy:err-ign",
            description="JA IGNORADA",
            amount_cents=2000,
            tx_date=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
            invoice_date=inv_cur,
            suggested_category="outros",
            review_status="ignorada",
        )

    headers = {"X-API-Key": "testkey"}

    # 422 — lista vazia
    assert client.post("/api/reviews/batch", headers=headers, json={"decisions": []}).status_code == 422

    # 422 — IDs duplicados
    assert (
        client.post(
            "/api/reviews/batch",
            headers=headers,
            json={
                "decisions": [
                    {"id": t_pend, "action": "ignore"},
                    {"id": t_pend, "action": "confirm", "category_name": "casa"},
                ]
            },
        ).status_code
        == 422
    )

    # 422 — categoria fora das 17 fixas
    assert (
        client.post(
            "/api/reviews/batch",
            headers=headers,
            json={"decisions": [{"id": t_pend, "action": "confirm", "category_name": "inexistente"}]},
        ).status_code
        == 422
    )

    # 422 — confirm sem category_name
    assert (
        client.post(
            "/api/reviews/batch",
            headers=headers,
            json={"decisions": [{"id": t_pend, "action": "confirm"}]},
        ).status_code
        == 422
    )

    # 404 — ID inexistente junto com item pendente válido (atomicidade: nenhum gravado)
    res_404_missing = client.post(
        "/api/reviews/batch",
        headers=headers,
        json={
            "decisions": [
                {"id": t_pend, "action": "confirm", "category_name": "casa"},
                {"id": 999999, "action": "ignore"},
            ]
        },
    )
    assert res_404_missing.status_code == 404

    # 404 — ID de origem webhook (isolamento de origem + atomicidade)
    res_404_webhook = client.post(
        "/api/reviews/batch",
        headers=headers,
        json={
            "decisions": [
                {"id": t_pend, "action": "confirm", "category_name": "casa"},
                {"id": t_webhook, "action": "ignore"},
            ]
        },
    )
    assert res_404_webhook.status_code == 404

    # 409 — tentativa de alterar categoria de item já confirmado
    res_409_conf = client.post(
        "/api/reviews/batch",
        headers=headers,
        json={
            "decisions": [
                {"id": t_pend, "action": "confirm", "category_name": "casa"},
                {"id": t_conf, "action": "confirm", "category_name": "saude"},
            ]
        },
    )
    assert res_409_conf.status_code == 409

    # 409 — tentativa de confirmar item já ignorado
    res_409_ign = client.post(
        "/api/reviews/batch",
        headers=headers,
        json={"decisions": [{"id": t_ign, "action": "confirm", "category_name": "outros"}]},
    )
    assert res_409_ign.status_code == 409

    # Garante que nenhuma mutação parcial vazou para o banco
    with Session(engine) as session:
        assert session.get(Transaction, t_pend).review_status == "pendente"
        assert session.get(Transaction, t_conf).category_name == "viagem"
        assert session.get(Transaction, t_ign).review_status == "ignorada"

    # 500 — erro de commit no banco
    def mock_commit(self):
        raise OperationalError("Mock commit error", params=None, orig=None)

    monkeypatch.setattr(Session, "commit", mock_commit)
    res_500 = client.post(
        "/api/reviews/batch",
        headers=headers,
        json={"decisions": [{"id": t_pend, "action": "confirm", "category_name": "casa"}]},
    )
    assert res_500.status_code == 500
