from fastapi.testclient import TestClient
import pytest

from src.app.api import reports
from src.app.core.config import settings
from src.app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def api_key():
    """Define a chave de API de teste e restaura o valor original ao final."""
    old_key = settings.webhook_api_key
    settings.webhook_api_key = "testkey"
    yield
    settings.webhook_api_key = old_key


def test_report_endpoint_requires_api_key():
    """Garante que o endpoint rejeita chamadas sem chave ou com chave inválida."""
    assert client.post("/api/reports/telegram").status_code in (401, 403)
    res = client.post("/api/reports/telegram", headers={"X-API-Key": "wrong"})
    assert res.status_code == 401


def test_report_endpoint_success(monkeypatch):
    """Garante resposta de sucesso quando o relatório é enviado."""

    async def fake_send() -> bool:
        return True

    monkeypatch.setattr(reports, "build_and_send_burn_rate_report", fake_send)
    res = client.post("/api/reports/telegram", headers={"X-API-Key": "testkey"})
    assert res.status_code == 200
    assert res.json()["status"] == "success"


def test_report_endpoint_telegram_failure_returns_502(monkeypatch):
    """Garante erro claro (502) quando o Telegram falha, sem expor credenciais."""

    async def fake_send() -> bool:
        return False

    monkeypatch.setattr(reports, "build_and_send_burn_rate_report", fake_send)
    res = client.post("/api/reports/telegram", headers={"X-API-Key": "testkey"})
    assert res.status_code == 502
    assert "testkey" not in res.text


def test_report_endpoint_unexpected_error_returns_500_redacted(monkeypatch):
    """Garante 500 sem vazar o texto da exceção (que pode conter segredos)."""

    async def fake_send() -> bool:
        raise RuntimeError("falha com testkey")

    monkeypatch.setattr(reports, "build_and_send_burn_rate_report", fake_send)
    res = client.post("/api/reports/telegram", headers={"X-API-Key": "testkey"})
    assert res.status_code == 500
    assert "testkey" not in res.text


def test_revisao_page_has_report_button_disabled_while_in_flight():
    """Garante que a tela `/revisao` expõe o botão e desabilita durante o envio."""
    html = client.get("/revisao").text
    assert "Gerar relatório no Telegram" in html
    assert "/api/reports/telegram" in html
    assert "reportBtn.disabled = true" in html
    assert "if (isSendingReport) return;" in html
