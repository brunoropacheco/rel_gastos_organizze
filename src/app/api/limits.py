from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from src.app.api.web_shell import render_limits_html
from src.app.core.security import verify_webhook_api_key
from src.app.db.session import get_session
from src.app.schemas.limit import LimitsResponse, LimitsUpdateRequest
from src.app.services.intel_service import (
    get_monthly_limits_sync,
    upsert_monthly_limits_sync,
)

router = APIRouter(tags=["Limits"])


@router.get("/api/limits", response_model=LimitsResponse)
def read_limits(session: Session = Depends(get_session)) -> LimitsResponse:
    """
    Retorna os limites mensais atuais das 17 categorias (em centavos) e a soma total.

    Args:
        session (Session): Sessão do banco de dados injetada pelo FastAPI.

    Returns:
        LimitsResponse: Objeto contendo o dicionário de limites e a soma total em centavos.
    """
    limits = get_monthly_limits_sync(session)
    total_cents = sum((v or 0) for v in limits.values())
    return LimitsResponse(status="success", limits=limits, total_cents=total_cents)


@router.put(
    "/api/limits",
    response_model=LimitsResponse,
    dependencies=[Depends(verify_webhook_api_key)],
)
def update_limits(
    payload: LimitsUpdateRequest,
    session: Session = Depends(get_session),
) -> LimitsResponse:
    """
    Atualiza os limites mensais das categorias existentes no banco de dados PostgreSQL.
    Protegido pela chave WEBHOOK_API_KEY via header X-API-Key.

    Args:
        payload (LimitsUpdateRequest): Novos valores de limites em centavos por categoria.
        session (Session): Sessão do banco de dados injetada pelo FastAPI.

    Returns:
        LimitsResponse: Objeto contendo os limites atualizados e a nova soma total em centavos.
    """
    try:
        updated_limits = upsert_monthly_limits_sync(session, payload.limits)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao salvar limites no banco de dados.",
        ) from exc

    total_cents = sum((v or 0) for v in updated_limits.values())
    return LimitsResponse(status="success", limits=updated_limits, total_cents=total_cents)


@router.get("/limites", response_class=HTMLResponse)
def limits_page(session: Session = Depends(get_session)) -> HTMLResponse:
    """
    Renderiza a página web mobile-first (`/limites`) para configuração dos limites
    mensais por categoria, compartilhando a navegação e a chave com `/revisao`.

    Args:
        session (Session): Sessão do banco de dados injetada pelo FastAPI.

    Returns:
        HTMLResponse: Página HTML interativa com os limites atuais carregados.
    """
    current_limits = get_monthly_limits_sync(session)
    return HTMLResponse(content=render_limits_html(current_limits))
