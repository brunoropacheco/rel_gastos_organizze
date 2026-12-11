from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy import and_, extract, func, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from src.app.api.web_shell import render_revisao_html
from src.app.core.security import verify_webhook_api_key
from src.app.db.session import get_session
from src.app.models.transaction import Transaction
from src.app.schemas.review import (
    PendingReviewsResponse,
    PendingTransactionItem,
    ReviewBatchRequest,
    ReviewBatchResponse,
)
from src.app.services.intel_service import FALLBACK_LIMITS
from src.app.services.pluggy_categories import (
    CARD_LABELS,
    PLUGGY_SOURCES,
    REVIEW_STATUS_CONFIRMED,
    REVIEW_STATUS_IGNORED,
    REVIEW_STATUS_PENDING,
)
from src.app.services.sync_service import get_current_cycle_month

router = APIRouter(tags=["Reviews"])


def _pending_cycle_filter(reference_date: Optional[date] = None):
    """
    Constrói o predicado SQLAlchemy para isolar transações Pluggy/projetadas
    pendentes pertencentes ao ciclo atual em BRT ou a faturas futuras.

    Args:
        reference_date: Data de referência opcional em BRT para cálculo do ciclo dia 10.

    Returns:
        Expressão booleana SQLAlchemy aplicável em consultas `select(Transaction)`.
    """
    cycle_month_str = get_current_cycle_month(reference_date)
    cycle_year = int(cycle_month_str[:4])
    cycle_month = int(cycle_month_str[5:7])

    return and_(
        Transaction.source.in_(PLUGGY_SOURCES),
        Transaction.review_status == REVIEW_STATUS_PENDING,
        Transaction.invoice_date.is_not(None),
        or_(
            extract("year", Transaction.invoice_date) > cycle_year,
            and_(
                extract("year", Transaction.invoice_date) == cycle_year,
                extract("month", Transaction.invoice_date) >= cycle_month,
            ),
        ),
    )


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Garante que datetimes lidos do banco (incluindo SQLite naive em testes) sejam
    serializados com timezone UTC explícito.

    Args:
        dt: Instância de `datetime` ou `None`.

    Returns:
        Instância de `datetime` timezone-aware em UTC ou `None`.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.get(
    "/api/reviews/pending",
    response_model=PendingReviewsResponse,
    dependencies=[Depends(verify_webhook_api_key)],
)
def list_pending_reviews(session: Session = Depends(get_session)) -> PendingReviewsResponse:
    """
    Lista as transações Pluggy/projetadas pendentes do ciclo atual BRT e futuros
    em ordem cronológica decrescente (`date DESC, id DESC`), acompanhadas das
    17 categorias fixas em ordem alfabética. Protegido por `X-API-Key`.

    Args:
        session: Sessão síncrona do banco de dados injetada pelo FastAPI.

    Returns:
        Objeto `PendingReviewsResponse` com contagem, categorias e fila pendente.
    """
    current_cycle_month = get_current_cycle_month()
    stmt = (
        select(Transaction)
        .where(_pending_cycle_filter())
        .order_by(Transaction.date.desc(), Transaction.id.desc())
    )
    rows = session.exec(stmt).all()

    items = [
        PendingTransactionItem(
            id=tx.id,
            date=_ensure_utc(tx.date),
            invoice_date=_ensure_utc(tx.invoice_date),
            invoice_month=(
                f"{tx.invoice_date.year:04d}-{tx.invoice_date.month:02d}"
                if tx.invoice_date is not None
                else None
            ),
            card_key=tx.card_key or "",
            card_label=CARD_LABELS.get(tx.card_key or "", tx.card_key or "Cartão"),
            description=tx.description,
            amount_cents=tx.amount_cents,
            installment=tx.installment,
            total_installments=tx.total_installments,
            is_projected=tx.is_projected,
            suggested_category=tx.suggested_category or "outros",
            category_name=tx.category_name or tx.suggested_category or "outros",
        )
        for tx in rows
        if tx.id is not None
    ]

    return PendingReviewsResponse(
        status="success",
        pending_count=len(items),
        current_cycle_month=current_cycle_month,
        categories=sorted(FALLBACK_LIMITS.keys()),
        items=items,
    )


@router.post(
    "/api/reviews/batch",
    response_model=ReviewBatchResponse,
    dependencies=[Depends(verify_webhook_api_key)],
)
def submit_review_batch(
    payload: ReviewBatchRequest,
    session: Session = Depends(get_session),
) -> ReviewBatchResponse:
    """
    Aplica um lote de decisões de revisão (`confirm` / `ignore`) de forma atômica e
    idempotente, gravando `reviewed_at` em UTC, preservando `suggested_category`
    imutável e rejeitando mutações conflitantes pós-revisão com `409 Conflict`.

    Args:
        payload: Lote validado contendo lista não vazia de decisões sem IDs duplicados.
        session: Sessão síncrona do banco de dados injetada pelo FastAPI.

    Returns:
        Objeto `ReviewBatchResponse` com contagens processadas e pendências restantes.

    Raises:
        HTTPException: `404` se algum ID não existir ou não for de origem Pluggy;
            `409` em tentativa conflitante sobre item já revisado; `500` em falha de banco.
    """
    requested_ids = [decision.id for decision in payload.decisions]
    rows = session.exec(select(Transaction).where(Transaction.id.in_(requested_ids))).all()
    tx_by_id = {tx.id: tx for tx in rows if tx.id is not None}

    now_utc = datetime.now(timezone.utc)
    confirmed = 0
    ignored = 0
    changed_category = 0
    dirty_transactions: list[Transaction] = []

    for decision in payload.decisions:
        tx = tx_by_id.get(decision.id)
        if tx is None or tx.source not in PLUGGY_SOURCES:
            session.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transação {decision.id} não encontrada na fila de revisão.",
            )

        if tx.review_status == REVIEW_STATUS_PENDING:
            if decision.action == "confirm":
                tx.review_status = REVIEW_STATUS_CONFIRMED
                tx.category_name = decision.category_name
                tx.reviewed_at = now_utc
                # suggested_category permanece imutável para medição de acurácia do de-para.
                confirmed += 1
                if tx.category_name != (tx.suggested_category or "outros"):
                    changed_category += 1
            else:
                tx.review_status = REVIEW_STATUS_IGNORED
                tx.reviewed_at = now_utc
                ignored += 1
            dirty_transactions.append(tx)
        elif tx.review_status == REVIEW_STATUS_CONFIRMED:
            if decision.action == "confirm" and decision.category_name == tx.category_name:
                # Reenvio idêntico aceito como no-op sem sobrescrever reviewed_at.
                confirmed += 1
            else:
                session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Transação {decision.id} já revisada e não pode ser alterada.",
                )
        elif tx.review_status == REVIEW_STATUS_IGNORED:
            if decision.action == "ignore":
                # Reenvio idêntico aceito como no-op sem sobrescrever reviewed_at.
                ignored += 1
            else:
                session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Transação {decision.id} já revisada e não pode ser alterada.",
                )

    try:
        for tx in dirty_transactions:
            session.add(tx)
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao salvar decisões de revisão no banco de dados.",
        ) from exc

    remaining_pending = session.exec(
        select(func.count()).select_from(Transaction).where(_pending_cycle_filter())
    ).one()

    return ReviewBatchResponse(
        status="success",
        processed=len(payload.decisions),
        confirmed=confirmed,
        ignored=ignored,
        changed_category=changed_category,
        remaining_pending=int(remaining_pending),
    )


@router.get("/revisao", response_class=HTMLResponse)
def revisao_page() -> HTMLResponse:
    """
    Renderiza a página web mobile-first de revisão de gastos (`/revisao`) sem
    embutir nenhuma transação no HTML inicial (leitura autenticada via `X-API-Key`).

    Args:
        Nenhum.

    Returns:
        Documento HTML5 completo da tela de revisão integrado à barra de abas compartilhada.
    """
    return HTMLResponse(content=render_revisao_html())
