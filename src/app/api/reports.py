import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from src.app.core.config import settings
from src.app.core.security import verify_webhook_api_key
from src.app.services.pluggy_client import extract_url_password, redact_secrets
from src.app.services.report_service import build_and_send_burn_rate_report

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Reports"])

# Impede envios simultâneos do relatório (ex.: duplo clique ou múltiplas abas).
_report_lock = asyncio.Lock()


class TelegramReportResponse(BaseModel):
    """Resposta do disparo instantâneo do relatório no Telegram."""

    status: str
    message: str


@router.post(
    "/api/reports/telegram",
    response_model=TelegramReportResponse,
    dependencies=[Depends(verify_webhook_api_key)],
)
async def send_telegram_report() -> TelegramReportResponse:
    """
    Calcula o relatório de burn-rate (mesma lógica do relatório agendado, em centavos)
    e o envia imediatamente ao Telegram via CallMeBot. Protegido por `X-API-Key`
    (mesma chave da página de limites). Nunca expõe credenciais na resposta ou nos logs.

    Args:
        Nenhum.

    Returns:
        `TelegramReportResponse` com `status="success"` quando o envio foi concluído.

    Raises:
        HTTPException: `409` se já houver um envio em andamento; `502` se o Telegram
            recusar/falhar; `500` em erro inesperado no cálculo do relatório.
    """
    if _report_lock.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um envio de relatório em andamento. Aguarde alguns segundos.",
        )

    async with _report_lock:
        try:
            sent = await build_and_send_burn_rate_report()
        except Exception as exc:
            safe_err = redact_secrets(
                str(exc),
                (
                    settings.pluggy_client_secret,
                    settings.webhook_api_key,
                    settings.callmebot_user,
                    extract_url_password(settings.database_url),
                ),
            )
            logger.error("Erro inesperado ao gerar relatório sob demanda: %s", safe_err)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao calcular o relatório. Tente novamente.",
            ) from None

    if not sent:
        logger.error("Falha ao enviar relatório sob demanda via Telegram.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Não foi possível enviar o relatório ao Telegram. Tente novamente.",
        )

    logger.info("Relatório sob demanda enviado ao Telegram.")
    return TelegramReportResponse(status="success", message="Relatório enviado ao Telegram.")
