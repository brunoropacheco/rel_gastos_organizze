from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy import extract, func
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from src.app.api.web_shell import render_transacoes_html
from src.app.core.config import settings
from src.app.core.security import verify_webhook_api_key
from src.app.db.session import get_session
from src.app.models.transaction import Transaction
from src.app.schemas.transaction import (
    CardOption,
    ReviewedTransactionItem,
    TransactionListResponse,
    TransactionPatchRequest,
    TransactionPatchResponse,
)
from src.app.services.intel_service import FALLBACK_LIMITS
from src.app.services.pluggy_categories import (
    CARD_LABELS,
    PLUGGY_SOURCES,
    REVIEW_STATUS_CONFIRMED,
    REVIEW_STATUS_PENDING,
    REVIEWED_STATUSES,
)
from src.app.services.pluggy_client import extract_url_password, redact_secrets
from src.app.services.sync_service import get_current_cycle_month

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Transactions"])

INVOICE_MONTH_PATTERN = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
VALID_CARD_KEYS: tuple[str, ...] = tuple(CARD_LABELS.keys())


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


def _format_invoice_month(invoice_date: Optional[datetime]) -> Optional[str]:
    """
    Formata `invoice_date` como competência `YYYY-MM` ou retorna `None` se ausente.

    Args:
        invoice_date: Data de fechamento da fatura ou `None`.

    Returns:
        String no formato `YYYY-MM` ou `None`.
    """
    if invoice_date is None:
        return None
    return f"{invoice_date.year:04d}-{invoice_date.month:02d}"


def _parse_invoice_month(raw_value: str) -> str:
    """
    Valida uma competência de fatura no formato estrito `YYYY-MM` com ano > 0001.

    Args:
        raw_value: String de entrada já sem espaços nas bordas.

    Returns:
        String `YYYY-MM` validada.

    Raises:
        HTTPException: `422 Unprocessable Entity` quando o formato ou o ano for inválido.
    """
    match = INVOICE_MONTH_PATTERN.match(raw_value)
    if not match or int(match.group(1)) <= 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Parâmetro 'invoice_month' inválido. Use YYYY-MM ou 'all'.",
        )
    return raw_value


def _resolve_default_invoice_month(
    current_cycle_month: str,
    available_invoices: list[str],
) -> Optional[str]:
    """
    Resolve a fatura padrão inteligente quando `invoice_month` não é informado:
    ciclo atual BRT se presente em `available_invoices`, senão a fatura mais
    recente disponível, senão `None`.

    Args:
        current_cycle_month: Competência atual em BRT (`YYYY-MM`).
        available_invoices: Lista de competências `YYYY-MM` disponíveis em ordem decrescente.

    Returns:
        Competência `YYYY-MM` escolhida ou `None` quando não há faturas datadas.
    """
    if current_cycle_month in available_invoices:
        return current_cycle_month
    if available_invoices:
        return available_invoices[0]
    return None


def _serialize_reviewed_item(tx: Transaction) -> ReviewedTransactionItem:
    """
    Serializa uma instância ORM `Transaction` já revisada para o contrato de API,
    sinalizando `category_is_fallback=True` quando o registro não possuir
    `category_name` válido salvo nas 17 chaves fixas.

    Args:
        tx: Transação ORM pertencente a `PLUGGY_SOURCES` com status revisado.

    Returns:
        Instância `ReviewedTransactionItem` pronta para serialização JSON.
    """
    suggested = tx.suggested_category if tx.suggested_category in FALLBACK_LIMITS else "outros"
    if tx.category_name in FALLBACK_LIMITS:
        resolved_category = tx.category_name
        category_is_fallback = False
    else:
        resolved_category = suggested
        category_is_fallback = True

    card_key = tx.card_key or ""
    return ReviewedTransactionItem(
        id=int(tx.id),
        date=_ensure_utc(tx.date),
        invoice_date=_ensure_utc(tx.invoice_date),
        invoice_month=_format_invoice_month(tx.invoice_date),
        card_key=card_key,
        card_label=CARD_LABELS.get(card_key, card_key or "Cartão"),
        description=tx.description,
        amount_cents=tx.amount_cents,
        installment=tx.installment,
        total_installments=tx.total_installments,
        is_projected=tx.is_projected,
        suggested_category=suggested,
        category_name=resolved_category,
        category_is_fallback=category_is_fallback,
        review_status=tx.review_status,
        reviewed_at=_ensure_utc(tx.reviewed_at),
    )


def _sanitize_db_error(exc: Exception) -> str:
    """
    Remove credenciais configuradas da representação textual de uma exceção de banco
    antes de registrá-la em log.

    Args:
        exc: Exceção capturada durante operação de persistência.

    Returns:
        Texto sanitizado com segredos substituídos por `[REDACTED]`.
    """
    secrets = (
        settings.pluggy_client_secret,
        settings.webhook_api_key,
        settings.callmebot_user,
        extract_url_password(settings.database_url),
    )
    return redact_secrets(str(exc), secrets)


@router.get("/transacoes", response_class=HTMLResponse)
def transacoes_page() -> HTMLResponse:
    """
    Renderiza a página web mobile-first de histórico de transações (`/transacoes`)
    sem embutir nenhum dado financeiro no HTML inicial (leitura via `X-API-Key`).

    Args:
        Nenhum.

    Returns:
        Documento HTML5 completo da tela de transações integrado à barra de 3 abas.
    """
    return HTMLResponse(content=render_transacoes_html())


@router.get(
    "/api/transactions",
    response_model=TransactionListResponse,
    dependencies=[Depends(verify_webhook_api_key)],
)
def list_reviewed_transactions(
    q: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    invoice_month: Optional[str] = Query(default=None),
    card_key: Optional[str] = Query(default=None),
    review_status: Literal["all", "confirmada", "ignorada"] = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> TransactionListResponse:
    """
    Lista transações Pluggy revisadas (`confirmada` e `ignorada`) dos cartões
    Santander AA e Itaú Azul com filtros combináveis (`AND`), seleção padrão
    inteligente de fatura em BRT e paginação `limit`/`offset`. Protegido por `X-API-Key`.

    Args:
        q: Termo opcional de busca case-insensitive na descrição do estabelecimento.
        category: Filtro opcional por uma das 17 chaves fixas (ou `"all"`/vazio).
        invoice_month: Competência `YYYY-MM`, `"all"` ou omitido para padrão inteligente BRT.
        card_key: Filtro opcional por cartão (`"santander_aa"`, `"itau_azul"` ou `"all"`/vazio).
        review_status: Recorte de status revisado (`"all"`, `"confirmada"` ou `"ignorada"`).
        limit: Quantidade máxima de itens retornados (1 a 200; padrão 50).
        offset: Deslocamento inicial para paginação incremental (padrão 0).
        session: Sessão síncrona do banco de dados injetada pelo FastAPI.

    Returns:
        Objeto `TransactionListResponse` com contagem, metadados de filtros e página de itens.

    Raises:
        HTTPException: `422 Unprocessable Entity` para parâmetros de filtro inválidos.
    """
    q_clean = q.strip() if q is not None else ""

    category_clean: Optional[str] = None
    if category is not None:
        raw_cat = category.strip()
        if raw_cat and raw_cat != "all":
            if raw_cat not in FALLBACK_LIMITS:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Categoria inválida: {raw_cat!r}.",
                )
            category_clean = raw_cat

    card_key_clean: Optional[str] = None
    if card_key is not None:
        raw_card = card_key.strip()
        if raw_card and raw_card != "all":
            if raw_card not in CARD_LABELS:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Cartão inválido: {raw_card!r}.",
                )
            card_key_clean = raw_card

    invoice_mode: Literal["default", "all", "month"] = "default"
    explicit_month: Optional[str] = None
    if invoice_month is not None:
        raw_invoice = invoice_month.strip()
        if raw_invoice == "all":
            invoice_mode = "all"
        elif raw_invoice:
            invoice_mode = "month"
            explicit_month = _parse_invoice_month(raw_invoice)

    base_scope = (
        Transaction.source.in_(PLUGGY_SOURCES),
        Transaction.card_key.in_(VALID_CARD_KEYS),
        Transaction.review_status.in_(REVIEWED_STATUSES),
    )

    has_any_reviewed = (
        session.exec(select(Transaction.id).where(*base_scope).limit(1)).first() is not None
    )

    year_expr = extract("year", Transaction.invoice_date)
    month_expr = extract("month", Transaction.invoice_date)
    invoice_rows = session.exec(
        select(year_expr, month_expr)
        .where(*base_scope, Transaction.invoice_date.is_not(None))
        .distinct()
        .order_by(year_expr.desc(), month_expr.desc())
    ).all()
    available_invoices = [
        f"{int(year):04d}-{int(month):02d}"
        for year, month in invoice_rows
        if year is not None and month is not None
    ]

    current_cycle_month = get_current_cycle_month()
    if invoice_mode == "all":
        applied_invoice_month = None
    elif invoice_mode == "month":
        applied_invoice_month = explicit_month
    else:
        applied_invoice_month = _resolve_default_invoice_month(
            current_cycle_month,
            available_invoices,
        )

    conditions = [
        Transaction.source.in_(PLUGGY_SOURCES),
        Transaction.card_key.in_(VALID_CARD_KEYS),
        Transaction.review_status.in_(
            REVIEWED_STATUSES if review_status == "all" else (review_status,)
        ),
    ]
    if applied_invoice_month is not None:
        target_year = int(applied_invoice_month[:4])
        target_month = int(applied_invoice_month[5:7])
        conditions.extend(
            [
                Transaction.invoice_date.is_not(None),
                extract("year", Transaction.invoice_date) == target_year,
                extract("month", Transaction.invoice_date) == target_month,
            ]
        )
    if card_key_clean is not None:
        conditions.append(Transaction.card_key == card_key_clean)
    if category_clean is not None:
        conditions.append(Transaction.category_name == category_clean)
    if q_clean:
        conditions.append(
            func.lower(Transaction.description).contains(q_clean.lower(), autoescape=True)
        )

    total_count = int(
        session.exec(select(func.count()).select_from(Transaction).where(*conditions)).one()
    )
    # Soma assinada em centavos (sem abs(), estornos negativos abatem o total).
    # Na visão 'all', ignora itens 'ignorada' para refletir o gasto real do recorte;
    # na visão 'ignorada', soma os itens ignorados filtrados.
    total_conditions = list(conditions)
    if review_status == "all":
        total_conditions.append(Transaction.review_status == REVIEW_STATUS_CONFIRMED)
    total_amount_cents = int(
        session.exec(
            select(func.coalesce(func.sum(Transaction.amount_cents), 0)).where(*total_conditions)
        ).one()
    )
    rows = session.exec(
        select(Transaction)
        .where(*conditions)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    items = [_serialize_reviewed_item(tx) for tx in rows if tx.id is not None]
    has_more = (offset + len(items)) < total_count

    return TransactionListResponse(
        status="success",
        total_count=total_count,
        total_amount_cents=total_amount_cents,
        has_more=has_more,
        limit=limit,
        offset=offset,
        current_cycle_month=current_cycle_month,
        applied_invoice_month=applied_invoice_month,
        available_invoices=available_invoices,
        categories=sorted(FALLBACK_LIMITS.keys()),
        cards=[CardOption(key=k, label=v) for k, v in CARD_LABELS.items()],
        has_any_reviewed=has_any_reviewed,
        items=items,
    )


@router.patch(
    "/api/transactions/{transaction_id}",
    response_model=TransactionPatchResponse,
    dependencies=[Depends(verify_webhook_api_key)],
)
def patch_reviewed_transaction(
    payload: TransactionPatchRequest,
    transaction_id: int = Path(..., ge=1),
    session: Session = Depends(get_session),
) -> TransactionPatchResponse:
    """
    Aplica edição retroativa restrita de `category_name` e/ou `review_status`
    (`confirmada ↔ ignorada`) em uma transação Pluggy já revisada, preservando
    `suggested_category` estritamente imutável, mantendo idempotência em reenvios
    e emitindo telemetria segura `transaction_retroactive_edit` apenas em mutação efetiva.

    Args:
        payload: Campos mutáveis validados (`category_name` e/ou `review_status`).
        transaction_id: Identificador positivo da transação alvo.
        session: Sessão síncrona do banco de dados injetada pelo FastAPI.

    Returns:
        Objeto `TransactionPatchResponse` com flag `changed` e o item atualizado.

    Raises:
        HTTPException: `404` se inexistente ou fora de `PLUGGY_SOURCES`/cartões monitorados;
            `409` se a transação ainda estiver `pendente`; `422` se tentativa de confirmar
            resultar sem categoria válida; `500` em falha de persistência no banco.
    """
    tx = session.get(Transaction, transaction_id)
    if (
        tx is None
        or tx.source not in PLUGGY_SOURCES
        or tx.card_key not in CARD_LABELS
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transação não encontrada.",
        )

    if tx.review_status == REVIEW_STATUS_PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esta transação ainda está pendente. Revise-a na aba Revisão.",
        )

    old_status = tx.review_status
    old_category = tx.category_name

    target_status = payload.review_status if payload.review_status is not None else tx.review_status
    target_category = (
        payload.category_name if payload.category_name is not None else tx.category_name
    )

    if target_status == REVIEW_STATUS_CONFIRMED and (
        target_category is None or target_category not in FALLBACK_LIMITS
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Informe uma categoria válida dentre as 17 chaves fixas para confirmar a transação.",
        )

    status_changed = target_status != old_status
    category_changed = (
        payload.category_name is not None and payload.category_name != old_category
    )

    if not status_changed and not category_changed:
        return TransactionPatchResponse(
            status="success",
            changed=False,
            item=_serialize_reviewed_item(tx),
        )

    tx.review_status = target_status
    if payload.category_name is not None:
        tx.category_name = payload.category_name
    # suggested_category permanece estritamente imutável (E06-INV-3).
    tx.reviewed_at = datetime.now(timezone.utc)

    try:
        session.add(tx)
        session.commit()
        session.refresh(tx)
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error(
            "transaction_retroactive_edit_error tx_id=%s detail=%s",
            transaction_id,
            _sanitize_db_error(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao salvar alteração da transação no banco de dados.",
        ) from exc

    logger.info(
        "transaction_retroactive_edit tx_id=%s card_key=%s invoice_month=%s "
        "old_status=%s new_status=%s category_changed=%s old_category=%s "
        "new_category=%s is_projected=%s",
        tx.id,
        tx.card_key or "none",
        _format_invoice_month(tx.invoice_date) or "none",
        old_status,
        tx.review_status,
        str(category_changed).lower(),
        old_category or "none",
        tx.category_name or "none",
        str(bool(tx.is_projected)).lower(),
    )

    return TransactionPatchResponse(
        status="success",
        changed=True,
        item=_serialize_reviewed_item(tx),
    )
