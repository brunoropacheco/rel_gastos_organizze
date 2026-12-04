from unittest.mock import MagicMock, patch

import httpx
import pytest

from src.app.core.config import settings
from src.app.services.notify_service import format_telegram_message, send_telegram_message


def test_format_telegram_message():
    """Verifica formatação básica da mensagem burn-down no Telegram."""
    stats = {
        "total_budget_cents": 300000,
        "total_spent_cents": 150000,
        "projected_fixed_expenses_cents": 50000,
        "remaining_budget_cents": 100000,
        "days_remaining": 10,
        "daily_target_cents": 10000,
    }

    message = format_telegram_message(stats)

    assert "3.000,00" in message
    assert "1.500,00" in message
    assert "500,00" in message
    assert "1.000,00" in message
    assert "10" in message
    assert "100,00" in message
    assert "🔥" in message or "📊" in message or "💰" in message
    assert "pendente" not in message.lower()


def test_format_telegram_message_negative_category_renders_zero_percent_bar():
    """
    Garante que categoria com saldo gasto líquido negativo (estorno > compras)
    renderiza barra de progresso em 0% (`[░░░░░]`) e exibe saldo livre ampliado,
    sem nenhum aviso de pendências no texto.
    """
    stats = {
        "total_budget_cents": 500000,
        "total_spent_cents": -99000,
        "projected_fixed_expenses_cents": 0,
        "remaining_budget_cents": 599000,
        "days_remaining": 5,
        "daily_target_cents": 119800,
        "qtde_parcelado": 1,
        "qtde_ultima_parcela": 0,
        "categories_data": {
            "viagem": {
                "limit_cents": 260000,
                "spent_cents": -99000,
                "remaining_cents": 359000,
                "daily_target": 71800,
            },
            "compras": {
                "limit_cents": 100000,
                "spent_cents": 100000,
                "remaining_cents": 0,
                "daily_target": 0,
            },
        },
    }

    message = format_telegram_message(stats)
    assert "Progresso: [░░░░░░░░░░] 0%" in message
    assert "[░░░░░] Viagem: R$ 3.590,00 livre" in message
    assert "[█████] Compras: R$ 0,00 livre" in message
    assert "pendente" not in message.lower()


@pytest.mark.asyncio
@patch("src.app.services.notify_service.httpx.AsyncClient.get")
async def test_send_telegram_message_success(mock_get):
    """Valida envio bem-sucedido via CallMeBot."""
    mock_response = MagicMock()
    mock_response.text = "Message sent"
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    with patch.object(settings, "callmebot_user", "123456789"):
        result = await send_telegram_message("Test Message")
        assert result is True

        mock_get.assert_called_once()
        url_called = mock_get.call_args[0][0]
        assert "api.callmebot.com" in url_called
        assert "user=123456789" in url_called
        assert "text=Test%20Message" in url_called


@pytest.mark.asyncio
@patch("src.app.services.notify_service.httpx.AsyncClient.get")
async def test_send_telegram_message_failure_no_log_leak(mock_get, caplog):
    """Garante que falhas de envio nunca vazam a credencial CALLMEBOT_USER em logs."""
    mock_get.side_effect = httpx.RequestError(
        "Network error",
        request=httpx.Request(
            "GET",
            "https://api.callmebot.com/text.php?user=123456789&text=Test",
        ),
    )

    with patch.object(settings, "callmebot_user", "123456789"):
        result = await send_telegram_message("Test Message")
        assert result is False

        for record in caplog.records:
            assert "123456789" not in record.message
