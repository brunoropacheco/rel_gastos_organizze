import logging

from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from src.app.core.config import settings
from src.app.services.intel_service import calculate_burn_rate_velocity
from src.app.services.notify_service import format_telegram_message, send_telegram_message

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


async def build_and_send_burn_rate_report() -> bool:
    """
    Calcula o relatório de burn-rate do ciclo atual (somente gastos confirmados, em
    centavos inteiros) e o envia imediatamente ao Telegram via CallMeBot, usando a
    mesma lógica do relatório agendado das 07h/22h.

    Args:
        Nenhum.

    Returns:
        `True` se a mensagem foi enviada com sucesso; `False` caso contrário.
    """
    async_db_url, connect_args = build_async_db_url(settings.database_url)
    async_engine = create_async_engine(async_db_url, connect_args=connect_args)
    try:
        async with AsyncSession(async_engine) as async_session:
            stats = await calculate_burn_rate_velocity(async_session)
        message = format_telegram_message(stats)
        return await send_telegram_message(message)
    finally:
        await async_engine.dispose()
