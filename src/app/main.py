from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from src.app.api import limits, reports, reviews, transactions, webhooks
from src.app.core.logging import configure_third_party_loggers

configure_third_party_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gerencia eventos de inicialização e encerramento da aplicação FastAPI.

    Args:
        app: Instância da aplicação FastAPI.

    Returns:
        Context manager assíncrono de ciclo de vida.
    """
    configure_third_party_loggers()
    # A inicialização do banco é feita exclusivamente via Alembic.
    yield


app = FastAPI(
    title="Co-Piloto Financeiro",
    description="Backend FastAPI para ingestão via Meu Pluggy, revisão de gastos e controle de limites mensais.",
    version="0.2.0",
    lifespan=lifespan,
)

app.include_router(webhooks.router)
app.include_router(limits.router)
app.include_router(reviews.router)
app.include_router(transactions.router)
app.include_router(reports.router)


@app.get("/")
def root_redirect() -> RedirectResponse:
    """
    Redireciona a rota raiz (`/`) para a tela principal de revisão (`/revisao`).

    Args:
        Nenhum.

    Returns:
        Resposta HTTP 307 apontando para `/revisao`.
    """
    return RedirectResponse(url="/revisao", status_code=307)


@app.get("/health")
def health_check() -> dict[str, str]:
    """
    Endpoint de verificação de saúde da aplicação.

    Args:
        Nenhum.

    Returns:
        Dicionário indicando status operacional.
    """
    return {"status": "ok"}
