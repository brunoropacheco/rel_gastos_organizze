import datetime
import logging
from typing import Dict, Optional

from sqlalchemy import extract
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlmodel import Session, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.app.models.limit import CategoryLimit
from src.app.models.transaction import Transaction
from src.app.services.pluggy_categories import (
    BRT,
    CARD_KEY_ITAU,
    CARD_KEY_SANTANDER,
    PLUGGY_SOURCES,
    REVIEW_STATUS_CONFIRMED,
    REVIEW_STATUS_PENDING,
)

logger = logging.getLogger(__name__)

# Limites mensais padrão (17 categorias fixas) em centavos inteiros.
FALLBACK_LIMITS: Dict[str, int] = {
    "alimentacao_casa": 120000,
    "anuidade": 23600,
    "assinaturas": 44600,
    "beleza": 20000,
    "casa": 250000,
    "compras": 108700,
    "delivery": 75000,
    "diversao-comida": 130000,
    "diversao-lazer": 100000,
    "educacao": 261500,
    "esporte": 0,
    "marketing": 79900,
    "outros": 5000,
    "saude": 70000,
    "seguro_carro": 40700,
    "transp(ub+gas+vel+ccr)": 190000,
    "viagem": 260000,
}


def get_brt_today() -> datetime.date:
    """
    Retorna a data corrente no fuso horário de Brasília (`BRT = UTC-3`).
    Evita virada prematura do ciclo no dia 10 às 22h BRT (que já é dia 11 em UTC).

    Args:
        Nenhum.

    Returns:
        Instância de `datetime.date` correspondente ao dia atual em BRT.
    """
    return datetime.datetime.now(BRT).date()


async def get_monthly_limits(session: AsyncSession) -> Dict[str, int]:
    """
    Busca os limites mensais configurados na tabela `CategoryLimit`.
    Caso não existam limites cadastrados ou ocorra erro de conexão, retorna o fallback padrão.

    Args:
        session: Sessão assíncrona ativa do banco de dados (SQLModel).

    Returns:
        Dicionário mapeando categorias (`str`) para limites em centavos (`int`).
    """
    try:
        result = await session.exec(select(CategoryLimit))
        limits = result.all()

        merged_limits = FALLBACK_LIMITS.copy()
        if limits:
            for limit in limits:
                if limit.category in merged_limits:
                    merged_limits[limit.category] = limit.limit_cents
        else:
            logger.warning("Nenhum limite configurado encontrado. Utilizando fallback padrão.")

        return merged_limits
    except OperationalError:
        logger.exception("Erro de conexão ao buscar limites mensais do banco. Utilizando fallback padrão.")
        return FALLBACK_LIMITS.copy()


async def get_total_limits(session: AsyncSession) -> int:
    """
    Calcula o orçamento mensal total somando os limites das 17 categorias fixas.

    Args:
        session: Sessão assíncrona ativa do banco de dados.

    Returns:
        Soma total dos limites em centavos inteiros.
    """
    limits = await get_monthly_limits(session)
    return sum((v or 0) for v in limits.values())


def get_monthly_limits_sync(session: Session) -> Dict[str, int]:
    """
    Busca de forma síncrona os limites mensais das 17 categorias fixas,
    mesclando os registros salvos na tabela `CategoryLimit` sobre `FALLBACK_LIMITS`.

    Args:
        session: Sessão síncrona ativa do banco de dados (SQLModel).

    Returns:
        Dicionário mapeando as 17 categorias para valores em centavos.
    """
    merged_limits = FALLBACK_LIMITS.copy()
    try:
        limits = session.exec(select(CategoryLimit)).all()
        if limits:
            for limit in limits:
                if limit.category in merged_limits:
                    merged_limits[limit.category] = limit.limit_cents
        return merged_limits
    except SQLAlchemyError:
        logger.exception("Erro ao buscar limites mensais (sync) no banco. Utilizando fallback padrão.")
        return FALLBACK_LIMITS.copy()


def upsert_monthly_limits_sync(session: Session, new_limits: Dict[str, int]) -> Dict[str, int]:
    """
    Atualiza ou insere (upsert) os limites mensais das categorias existentes no banco.

    Args:
        session: Sessão síncrona ativa do banco de dados (SQLModel).
        new_limits: Dicionário de categorias existentes para novos limites em centavos.

    Returns:
        Dicionário completo atualizado das 17 categorias em centavos.
    """
    try:
        existing_records = session.exec(select(CategoryLimit)).all()
        existing_by_cat = {rec.category: rec for rec in existing_records}

        for category, limit_cents in new_limits.items():
            if category not in FALLBACK_LIMITS:
                raise ValueError(f"Categoria não permitida: {category}")
            if (
                isinstance(limit_cents, bool)
                or not isinstance(limit_cents, int)
                or limit_cents < 0
                or limit_cents > 2147483647
            ):
                raise ValueError(
                    f"O limite para '{category}' deve ser um inteiro entre 0 e 2147483647 centavos."
                )

            if category in existing_by_cat:
                record = existing_by_cat[category]
                record.limit_cents = limit_cents
                session.add(record)
            else:
                new_rec = CategoryLimit(category=category, limit_cents=limit_cents)
                session.add(new_rec)
                existing_by_cat[category] = new_rec

        session.commit()
    except SQLAlchemyError:
        session.rollback()
        logger.exception("Erro ao salvar limites mensais no banco de dados.")
        raise

    merged_limits = FALLBACK_LIMITS.copy()
    for cat, rec in existing_by_cat.items():
        if cat in merged_limits:
            merged_limits[cat] = rec.limit_cents
    return merged_limits


async def get_current_month_spent(
    session: AsyncSession,
    reference_date: Optional[datetime.date] = None,
) -> dict:
    """
    Consolida os gastos do ciclo da fatura atual (fechamento dia 10 em BRT `UTC-3`)
    somando exclusivamente transações Pluggy/projetadas com `review_status == 'confirmada'`
    em aritmética assinada (sem `abs()`, abatendo estornos negativos) e registra o evento
    estruturado `cycle_reconciliation` por cartão nos logs.

    Args:
        session: Sessão assíncrona ativa do banco de dados.
        reference_date: Data de referência opcional (padrão: data atual em BRT `UTC-3`).

    Returns:
        Dicionário com `total`, `spent_by_category`, `qtde_parcelado`,
        `qtde_ultima_parcela` e `end_date`.
    """
    if reference_date is None:
        reference_date = get_brt_today()

    if reference_date.day <= 10:
        target_month = reference_date.month
        target_year = reference_date.year
    else:
        target_month = reference_date.month + 1
        target_year = reference_date.year
        if target_month > 12:
            target_month = 1
            target_year += 1

    end_date = datetime.date(target_year, target_month, 10)

    try:
        statement = select(Transaction).where(
            Transaction.source.in_(PLUGGY_SOURCES),
            Transaction.invoice_date.is_not(None),
            extract("year", Transaction.invoice_date) == target_year,
            extract("month", Transaction.invoice_date) == target_month,
        )
        result = await session.exec(statement)
        cycle_txs = result.all()

        confirmed_txs = [
            tx for tx in cycle_txs if tx.review_status == REVIEW_STATUS_CONFIRMED
        ]
        pending_txs = [
            tx for tx in cycle_txs if tx.review_status == REVIEW_STATUS_PENDING
        ]

        # Soma assinada sem abs(): estornos negativos abatem o total e a categoria.
        total = sum(tx.amount_cents for tx in confirmed_txs)

        spent_by_category: Dict[str, int] = {}
        qtde_parcelado = 0
        qtde_ultima_parcela = 0
        santander_confirmed_cents = 0
        santander_projected_cents = 0
        itau_confirmed_cents = 0

        for tx in confirmed_txs:
            cat = (tx.category_name or "outros").lower()
            spent_by_category[cat] = spent_by_category.get(cat, 0) + tx.amount_cents

            if tx.total_installments and tx.total_installments > 1:
                qtde_parcelado += 1
                if tx.installment == tx.total_installments:
                    qtde_ultima_parcela += 1

            if tx.card_key == CARD_KEY_SANTANDER:
                if tx.is_projected:
                    santander_projected_cents += tx.amount_cents
                else:
                    santander_confirmed_cents += tx.amount_cents
            elif tx.card_key == CARD_KEY_ITAU:
                itau_confirmed_cents += tx.amount_cents

        pending_count = len(pending_txs)
        pending_cents = sum(tx.amount_cents for tx in pending_txs)

        logger.info(
            "cycle_reconciliation cycle=%04d-%02d santander_confirmed_cents=%d "
            "santander_projected_cents=%d itau_confirmed_cents=%d "
            "pending_count=%d pending_cents=%d",
            target_year,
            target_month,
            santander_confirmed_cents,
            santander_projected_cents,
            itau_confirmed_cents,
            pending_count,
            pending_cents,
        )

        return {
            "total": total,
            "spent_by_category": spent_by_category,
            "qtde_parcelado": qtde_parcelado,
            "qtde_ultima_parcela": qtde_ultima_parcela,
            "end_date": end_date,
        }
    except SQLAlchemyError:
        logger.exception("Erro de banco de dados ao buscar gastos do mês.")
        return {
            "total": 0,
            "spent_by_category": {},
            "qtde_parcelado": 0,
            "qtde_ultima_parcela": 0,
            "end_date": end_date,
        }


async def calculate_burn_rate_velocity(
    session: AsyncSession,
    projected_fixed_expenses_cents: int = 0,
    reference_date: Optional[datetime.date] = None,
) -> dict:
    """
    Calcula a velocidade de queima de caixa (Burn-Rate Velocity) do ciclo atual em BRT,
    subtraindo gastos confirmados assinados e gastos fixos projetados do orçamento total
    e dividindo pelos dias restantes até o dia 10.

    Args:
        session: Sessão assíncrona ativa do banco de dados.
        projected_fixed_expenses_cents: Gastos fixos projetados em centavos.
        reference_date: Data de referência opcional (padrão: data atual em BRT `UTC-3`).

    Returns:
        Dicionário com orçamento total, gasto líquido confirmado, saldo restante,
        dias restantes, meta diária, contagens de parcelados e detalhamento por categoria.
    """
    if reference_date is None:
        reference_date = get_brt_today()

    total_budget_cents = await get_total_limits(session)
    spent_data = await get_current_month_spent(session, reference_date)
    total_spent_cents = spent_data["total"]

    remaining_budget = total_budget_cents - total_spent_cents - projected_fixed_expenses_cents

    end_date = spent_data.get("end_date")
    if isinstance(end_date, datetime.datetime):
        end_date = end_date.date()

    days_remaining = (end_date - reference_date).days

    if days_remaining <= 0:
        daily_target = remaining_budget
    else:
        daily_target = remaining_budget // days_remaining

    monthly_limits = await get_monthly_limits(session)
    spent_by_category = spent_data.get("spent_by_category", {})
    categories_data = {}

    for cat, limit_cents in monthly_limits.items():
        c_spent = spent_by_category.get(cat, 0)
        if limit_cents == 0 and c_spent == 0:
            continue

        c_rem = limit_cents - c_spent
        categories_data[cat] = {
            "limit_cents": limit_cents,
            "spent_cents": c_spent,
            "remaining_cents": c_rem,
            "daily_target": c_rem // days_remaining if days_remaining > 0 else c_rem,
        }

    return {
        "total_budget_cents": total_budget_cents,
        "total_spent_cents": total_spent_cents,
        "projected_fixed_expenses_cents": projected_fixed_expenses_cents,
        "remaining_budget_cents": remaining_budget,
        "days_remaining": days_remaining,
        "daily_target_cents": daily_target,
        "qtde_parcelado": spent_data["qtde_parcelado"],
        "qtde_ultima_parcela": spent_data["qtde_ultima_parcela"],
        "categories_data": categories_data,
    }
