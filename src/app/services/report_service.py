from __future__ import annotations

import logging
from datetime import date
from typing import Optional, Sequence

from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from src.app.core.config import settings
from src.app.services.intel_service import calculate_burn_rate_velocity, get_brt_today
from src.app.services.notify_service import (
    FormattedTelegramReport,
    format_dual_cycle_report,
    format_single_cycle_report,
    is_dual_cycle_window,
    send_telegram_message,
)
from src.app.services.pluggy_client import PluggyItemHealth
from src.app.services.sync_service import (
    add_one_month,
    fetch_cards_health,
    get_current_cycle_month,
)

logger = logging.getLogger(__name__)


def build_async_db_url(sync_url: str) -> tuple[str, dict]:
    """
    Converte a URL síncrona do banco para o driver assíncrono (`asyncpg` ou `aiosqlite`).

    Args:
        sync_url: URL configurada em `settings.database_url`.

    Returns:
        Tupla `(async_db_url, connect_args)`.
    """
    async_db_url = sync_url.replace("postgresql://", "postgresql+asyncpg://")
    connect_args = {"ssl": "require"} if "postgres" in async_db_url else {}
    if "sqlite" in async_db_url:
        async_db_url = "sqlite+aiosqlite:///" + sync_url.split("///")[-1]
    return async_db_url, connect_args


def log_telegram_report_dispatch(report: FormattedTelegramReport, *, sent_ok: bool) -> None:
    """
    Emite a telemetria estruturada segura `telegram_report_dispatch` (`E07-M2`) sem
    expor texto do relatório, valores individuais nem credenciais.

    Args:
        report: Relatório formatado com metadados de modo, compactação e alertas.
        sent_ok: Resultado booleano do envio via CallMeBot.

    Returns:
        None.
    """
    cycles_str = ",".join(report.cycles) if report.cycles else "unknown"
    status_str = "ok" if sent_ok else "error"
    logger.info(
        "telegram_report_dispatch mode=%s cycles=%s compaction_level=%d "
        "compacted=%s encoded_len=%d alerts_count=%d status=%s",
        report.mode,
        cycles_str,
        report.compaction_level,
        str(report.compacted).lower(),
        report.encoded_len,
        report.alerts_count,
        status_str,
    )


async def generate_burn_rate_report(
    async_session: AsyncSession,
    *,
    reference_date: Optional[date] = None,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
) -> FormattedTelegramReport:
    """
    Calcula o burn-rate (único nos dias 1–8/11–31; visão dupla empilhada nos dias
    9 e 10 em BRT) e retorna o `FormattedTelegramReport` pronto para envio e telemetria.

    Args:
        async_session: Sessão assíncrona ativa do banco de dados.
        reference_date: Data de referência opcional em BRT (padrão: hoje em BRT).
        health_alerts: Snapshots opcionais de saúde dos itens Pluggy.

    Returns:
        Instância `FormattedTelegramReport` contendo texto e metadados de envio.
    """
    ref_date = reference_date or get_brt_today()
    current_cycle_month = get_current_cycle_month(ref_date)

    if is_dual_cycle_window(ref_date):
        next_cycle_month = add_one_month(current_cycle_month)
        current_stats = await calculate_burn_rate_velocity(
            async_session,
            reference_date=ref_date,
            target_cycle_month=current_cycle_month,
        )
        next_stats = await calculate_burn_rate_velocity(
            async_session,
            reference_date=ref_date,
            target_cycle_month=next_cycle_month,
        )
        return format_dual_cycle_report(
            current_stats,
            next_stats,
            reference_date=ref_date,
            current_cycle_month=current_cycle_month,
            next_cycle_month=next_cycle_month,
            health_alerts=health_alerts,
        )

    stats = await calculate_burn_rate_velocity(
        async_session,
        reference_date=ref_date,
        target_cycle_month=current_cycle_month,
    )
    return format_single_cycle_report(
        stats,
        cycle_month=current_cycle_month,
        health_alerts=health_alerts,
    )


async def build_and_send_burn_rate_report(
    *,
    reference_date: Optional[date] = None,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    check_pluggy_health: bool = True,
) -> bool:
    """
    Calcula o relatório de burn-rate (único ou visão dupla nos dias 9–10 BRT,
    somente gastos confirmados em centavos assinados), coleta opcionalmente a saúde
    read-only dos itens Pluggy com degradação graciosa e envia imediatamente ao
    Telegram via CallMeBot, registrando `telegram_report_dispatch`.

    Args:
        reference_date: Data de referência opcional em BRT.
        health_alerts: Lista explícita opcional de alertas Pluggy (evita consulta extra).
        check_pluggy_health: Quando `True` e `health_alerts is None`, consulta
            `fetch_cards_health(timeout=5.0)` com degradação graciosa para `[]`.

    Returns:
        `True` se a mensagem foi enviada com sucesso; `False` caso contrário.
    """
    resolved_alerts: Sequence[PluggyItemHealth]
    if health_alerts is not None:
        resolved_alerts = health_alerts
    elif check_pluggy_health:
        resolved_alerts = await fetch_cards_health(timeout=5.0)
    else:
        resolved_alerts = ()

    async_db_url, connect_args = build_async_db_url(settings.database_url)
    async_engine = create_async_engine(async_db_url, connect_args=connect_args)
    try:
        async with AsyncSession(async_engine) as async_session:
            report = await generate_burn_rate_report(
                async_session,
                reference_date=reference_date,
                health_alerts=resolved_alerts,
            )
        sent_ok = await send_telegram_message(report.text)
        log_telegram_report_dispatch(report, sent_ok=sent_ok)
        return sent_ok
    finally:
        await async_engine.dispose()
