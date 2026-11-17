import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool
from src.app.core.config import settings
from src.app.db.session import get_session
from src.app.main import app
from src.app.models.limit import CategoryLimit
from src.app.services.intel_service import FALLBACK_LIMITS, get_monthly_limits_sync

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def get_session_override():
    """Fornece uma sessão de banco em memória isolada para os testes de limites."""
    with Session(engine) as session:
        yield session


client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_db():
    """Configura e limpa o banco SQLite em memória e o override de sessão a cada teste."""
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


def test_get_limits_fallback_when_db_empty():
    """Verifica se GET /api/limits retorna as 17 categorias do fallback e a soma correta quando o banco está vazio."""
    response = client.get("/api/limits")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["limits"] == FALLBACK_LIMITS
    assert data["total_cents"] == sum(FALLBACK_LIMITS.values())


def test_get_limits_merges_db_values():
    """Verifica se GET /api/limits mescla registros salvos no banco sobre o fallback padrão."""
    with Session(engine) as session:
        session.add(CategoryLimit(category="casa", limit_cents=300000))
        session.commit()

    response = client.get("/api/limits")
    assert response.status_code == 200
    data = response.json()
    assert data["limits"]["casa"] == 300000
    expected_total = sum(FALLBACK_LIMITS.values()) - FALLBACK_LIMITS["casa"] + 300000
    assert data["total_cents"] == expected_total


def test_put_limits_success_insert_and_update():
    """Verifica se PUT /api/limits insere e atualiza (upsert) limites com chave de API válida."""
    # Primeira chamada: insere "casa" e "viagem"
    res1 = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {"casa": 280000, "viagem": 300000}},
    )
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["limits"]["casa"] == 280000
    assert data1["limits"]["viagem"] == 300000

    # Segunda chamada: atualiza "casa" existente e insere "saude"
    res2 = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {"casa": 310000, "saude": 90000}},
    )
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["limits"]["casa"] == 310000
    assert data2["limits"]["viagem"] == 300000
    assert data2["limits"]["saude"] == 90000

    with Session(engine) as session:
        saved = {rec.category: rec.limit_cents for rec in session.exec(select(CategoryLimit)).all()}
        assert saved == {"casa": 310000, "viagem": 300000, "saude": 90000}


def test_put_limits_unauthorized():
    """Verifica se PUT /api/limits rejeita chamadas sem chave ou com chave inválida sem alterar o banco."""
    res_no_key = client.put("/api/limits", json={"limits": {"casa": 500000}})
    assert res_no_key.status_code in (401, 403)

    res_bad_key = client.put(
        "/api/limits",
        headers={"X-API-Key": "chave-errada"},
        json={"limits": {"casa": 500000}},
    )
    assert res_bad_key.status_code == 401

    with Session(engine) as session:
        assert session.exec(select(CategoryLimit)).all() == []


def test_put_limits_rejects_unknown_category():
    """Verifica se PUT /api/limits retorna 422 ao tentar enviar categoria fora das 17 existentes."""
    res = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {"categoria_nova": 10000}},
    )
    assert res.status_code == 422


def test_put_limits_rejects_negative_value():
    """Verifica se PUT /api/limits retorna 422 ao tentar enviar valor negativo."""
    res = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {"casa": -500}},
    )
    assert res.status_code == 422


def test_put_limits_rejects_empty_bool_and_overflow():
    """Verifica se PUT /api/limits rejeita dicionário vazio, booleanos e valores acima do limite de int32."""
    res_empty = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {}},
    )
    assert res_empty.status_code == 422

    res_bool = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {"casa": True}},
    )
    assert res_bool.status_code == 422

    res_overflow = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {"casa": 2147483648}},
    )
    assert res_overflow.status_code == 422


def test_put_limits_db_error_returns_500(monkeypatch):
    """Verifica se PUT /api/limits faz rollback e retorna 500 quando ocorre falha de banco no commit."""
    def mock_commit(self):
        raise OperationalError("Mock commit failure", params=None, orig=None)

    monkeypatch.setattr(Session, "commit", mock_commit)
    res = client.put(
        "/api/limits",
        headers={"X-API-Key": "testkey"},
        json={"limits": {"casa": 250000}},
    )
    assert res.status_code == 500


def test_get_limites_html_page():
    """Verifica se GET /limites renderiza a página HTML interativa com as categorias, soma e botão salvar."""
    response = client.get("/limites")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text
    assert "Limites Mensais por Categoria" in html
    assert 'id="total-display"' in html
    assert 'id="save-btn"' in html
    assert "recalculateTotal" in html
    for category in FALLBACK_LIMITS.keys():
        assert category in html


def test_get_monthly_limits_sync_fallback_on_db_error(monkeypatch):
    """Verifica se get_monthly_limits_sync retorna FALLBACK_LIMITS caso ocorra erro no banco."""
    with Session(engine) as session:
        def mock_exec(*args, **kwargs):
            raise OperationalError("Mock DB error", params=None, orig=None)

        monkeypatch.setattr(session, "exec", mock_exec)
        limits = get_monthly_limits_sync(session)
        assert limits == FALLBACK_LIMITS
