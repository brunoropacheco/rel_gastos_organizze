import asyncio
import logging
import subprocess
import sys

from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import Session
from sqlmodel.ext.asyncio.session import AsyncSession

from src.app.core.config import settings
from src.app.db.session import engine
from src.app.services.intel_service import calculate_burn_rate_velocity
from src.app.services.notify_service import format_telegram_message, send_telegram_message
from src.app.services.pluggy_client import extract_url_password, redact_secrets
from src.app.services.sync_service import PluggySyncSummary, run_sync_and_reconcile

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_migrations() -> None:
    """
    Aplica todas as migrações pendentes do Alembic (`upgrade head`) antes do ciclo.

    Args:
        Nenhum.

    Returns:
        None.
    """
    logger.info("Executando migrações do banco de dados (Alembic)...")
    try:
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        logger.info("Migrações concluídas com sucesso.")
    except subprocess.CalledProcessError as exc:
        logger.error("Erro ao executar migrações: código de saída %s", exc.returncode)


def _build_async_db_url(sync_url: str) -> tuple[str, dict]:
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


async def run_jobs() -> PluggySyncSummary:
    """
    Executa o ciclo agendado completo (07h e 22h BRT): migrações → sincronização
    Meu Pluggy → cálculo de burn-rate confirmado em BRT → envio do relatório limpo
    no Telegram → log estruturado final `pluggy_sync_summary ... telegram=<ok|error>`.

    Em caso de falha pontual no Pluggy, preserva o banco intacto e prossegue com
    o relatório usando o último estado confirmado.

    Args:
        Nenhum.

    Returns:
        Resumo `PluggySyncSummary` da etapa de sincronização.
    """
    logger.info("Iniciando rotina CRON de 07h/22h BRT...")
    run_migrations()

    secrets = (
        settings.pluggy_client_secret,
        settings.webhook_api_key,
        settings.callmebot_user,
        extract_url_password(settings.database_url),
    )

    # 1. Sincronização Pluggy (isolada para não impedir envio do Telegram em falha pontual)
    logger.info("Executando sincronização do Meu Pluggy...")
    try:
        with Session(engine) as sync_session:
            sync_summary = await run_sync_and_reconcile(
                sync_session,
                emit_summary_log=False,
            )
    except Exception as exc:
        safe_err = redact_secrets(str(exc), secrets)
        logger.error("Erro inesperado na sincronização Meu Pluggy: %s", safe_err)
        sync_summary = PluggySyncSummary(status="error", cards_processed=0)
    logger.info("Sincronização finalizada com status=%s.", sync_summary.status)

    # 2. Cálculo de Burn-Rate Velocity (sobre estado confirmado em BRT) e envio Telegram
    logger.info("Calculando Burn-Rate Velocity...")
    async_db_url, connect_args = _build_async_db_url(settings.database_url)
    async_engine = create_async_engine(async_db_url, connect_args=connect_args)
    telegram_ok = False

    try:
        async with AsyncSession(async_engine) as async_session:
            stats = await calculate_burn_rate_velocity(async_session)

        logger.info("Enviando notificação no Telegram...")
        msg = format_telegram_message(stats)
        telegram_ok = await send_telegram_message(msg)

        if telegram_ok:
            logger.info("Notificação enviada com sucesso!")
        else:
            logger.error("Falha ao enviar notificação via Telegram.")
    except Exception as exc:
        safe_err = redact_secrets(str(exc), secrets)
        logger.error("Erro inesperado no cálculo/envio do ciclo: %s", safe_err)
        telegram_ok = False
    finally:
        await async_engine.dispose()

    telegram_status = "ok" if telegram_ok else "error"
    final_line = sync_summary.to_log_line(telegram_status=telegram_status)
    if sync_summary.status == "ok" and telegram_ok:
        logger.info(final_line)
    else:
        logger.error(final_line)

    logger.info("Rotina CRON finalizada.")
    return sync_summary


if __name__ == "__main__":
    asyncio.run(run_jobs())
