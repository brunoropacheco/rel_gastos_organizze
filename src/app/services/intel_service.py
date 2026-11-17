import datetime
import calendar
from typing import Dict
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select, func, Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from src.app.models.limit import CategoryLimit
from src.app.models.transaction import Transaction
import logging

logger = logging.getLogger(__name__)

# Fallback limits as a dictionary. Keys are category names, values are limits in cents.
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
    "viagem": 260000
}

async def get_monthly_limits(session: AsyncSession) -> Dict[str, int]:
    """
    Busca os limites mensais configurados na tabela CategoryLimit.
    Caso não existam limites cadastrados, retorna um dicionário padrão de fallback.
    
    Args:
        session (AsyncSession): Sessão ativa do banco de dados (SQLModel)
        
    Returns:
        Dict[str, int]: Dicionário mapeando categorias (str) para valores limites em centavos (int)
    """
    try:
        result = await session.exec(select(CategoryLimit))
        limits = result.all()
        
        merged_limits = FALLBACK_LIMITS.copy()
        if limits:
            for limit in limits:
                merged_limits[limit.category] = limit.limit_cents
        else:
            logger.warning("Nenhum limite configurado encontrado. Utilizando fallback padrão.")
            
        return merged_limits
    except OperationalError as e:
        logger.exception("Erro de conexão ao buscar limites mensais do banco. Utilizando fallback padrão.")
        return FALLBACK_LIMITS.copy()

async def get_total_limits(session: AsyncSession) -> int:
    """Calcula o limite total somando os limites de todas as categorias."""
    limits = await get_monthly_limits(session)
    return sum((v or 0) for v in limits.values())


def get_monthly_limits_sync(session: Session) -> Dict[str, int]:
    """
    Busca de forma síncrona os limites mensais das 17 categorias existentes,
    mesclando os registros salvos na tabela CategoryLimit sobre o FALLBACK_LIMITS.

    Args:
        session (Session): Sessão síncrona ativa do banco de dados (SQLModel).

    Returns:
        Dict[str, int]: Dicionário mapeando as categorias existentes para valores em centavos.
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
    Atualiza ou insere (upsert) os limites mensais das categorias existentes no banco de dados.

    Args:
        session (Session): Sessão síncrona ativa do banco de dados (SQLModel).
        new_limits (Dict[str, int]): Dicionário de categorias existentes para novos limites em centavos.

    Returns:
        Dict[str, int]: Dicionário completo atualizado de todas as 17 categorias em centavos.
    """
    try:
        existing_records = session.exec(select(CategoryLimit)).all()
        existing_by_cat = {rec.category: rec for rec in existing_records}

        for category, limit_cents in new_limits.items():
            if category not in FALLBACK_LIMITS:
                raise ValueError(f"Categoria não permitida: {category}")
            if isinstance(limit_cents, bool) or not isinstance(limit_cents, int) or limit_cents < 0 or limit_cents > 2147483647:
                raise ValueError(f"O limite para '{category}' deve ser um inteiro entre 0 e 2147483647 centavos.")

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

async def get_current_month_spent(session: AsyncSession, reference_date: datetime.date = None) -> dict:
    """
    Busca todas as transações do ciclo da fatura atual e soma seus valores (amount_cents).
    Também conta parcelamentos e compras na última parcela.
    O ciclo é definido pelo dia 10 (data de fechamento).
    """
    if reference_date is None:
        reference_date = datetime.datetime.now(datetime.timezone.utc).date()
        
    dia_limite = 10
    
    if reference_date.day <= dia_limite:
        end_date = datetime.datetime(reference_date.year, reference_date.month, dia_limite, 23, 59, 59, 999999, tzinfo=datetime.timezone.utc)
        start_month = reference_date.month - 1
        start_year = reference_date.year
    # Determinar a janela de fatura baseada no fechamento (dia 10)
    # Transações da fatura atual são aquelas cujo invoice_date vence no mês de referência.
    if reference_date.day <= 10:
        target_month = reference_date.month
        target_year = reference_date.year
    else:
        target_month = reference_date.month + 1
        target_year = reference_date.year
        if target_month > 12:
            target_month = 1
            target_year += 1
            
    try:
        # Import sqlite date extraction helper
        from sqlalchemy import extract
        statement = select(Transaction).where(
            extract('year', Transaction.invoice_date) == target_year,
            extract('month', Transaction.invoice_date) == target_month
        )
        result = await session.exec(statement)
        transactions = result.all()
        
        total = abs(sum(tx.amount_cents for tx in transactions))
        
        spent_by_category = {}
        qtde_parcelado = 0
        qtde_ultima_parcela = 0
        for tx in transactions:
            cat = tx.category_name or "outros"
            # Normalize to avoid case mismatch if needed (fallback keys are lowercase)
            cat = cat.lower()
            spent_by_category[cat] = spent_by_category.get(cat, 0) + tx.amount_cents
            
            if tx.total_installments and tx.total_installments > 1:
                qtde_parcelado += 1
                if tx.installment == tx.total_installments:
                    qtde_ultima_parcela += 1
                    
        # Converte valores gastos para positivo (despesas vêm negativas do Organizze)
        for cat in spent_by_category:
            spent_by_category[cat] = abs(spent_by_category[cat])
                    
        return {
            "total": total,
            "spent_by_category": spent_by_category,
            "qtde_parcelado": qtde_parcelado,
            "qtde_ultima_parcela": qtde_ultima_parcela,
            "end_date": datetime.datetime(target_year, target_month, 10).date()
        }
    except SQLAlchemyError as e:
        logger.exception("Erro de banco de dados ao buscar gastos do mês.")
        return {"total": 0, "spent_by_category": {}, "qtde_parcelado": 0, "qtde_ultima_parcela": 0, "end_date": reference_date}

async def calculate_burn_rate_velocity(
    session: AsyncSession, 
    projected_fixed_expenses_cents: int = 0,
    reference_date: datetime.date = None
) -> dict:
    """
    Calcula a velocidade de queima de caixa (Burn-Rate Velocity).
    Subtrai gastos realizados e gastos fixos do limite total,
    e divide pelos dias restantes no mês (até o dia 10).
    """
    if reference_date is None:
        reference_date = datetime.datetime.now(datetime.timezone.utc).date()
        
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
        if limit_cents == 0 and spent_by_category.get(cat, 0) == 0:
            continue # ignora categorias vazias que nao gastaram nada
            
        c_spent = spent_by_category.get(cat, 0)
        c_rem = limit_cents - c_spent
        categories_data[cat] = {
            "limit_cents": limit_cents,
            "spent_cents": c_spent,
            "remaining_cents": c_rem,
            "daily_target": c_rem // days_remaining if days_remaining > 0 else c_rem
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
        "categories_data": categories_data
    }
