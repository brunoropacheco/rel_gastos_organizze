import httpx
import pytest
import respx

from src.app.services.pluggy_client import (
    PluggyClient,
    PluggySyncError,
    amount_to_cents,
    redact_secrets,
    select_credit_account,
)


def test_amount_to_cents_preserves_sign_and_rounds_accurately():
    """Valida conversão exata para centavos inteiros com sinal (compras e estornos)."""
    assert amount_to_cents(149.99) == 14999
    assert amount_to_cents(-1490.0) == -149000
    assert amount_to_cents("19.995") == 2000
    assert amount_to_cents("-0.01") == -1
    assert amount_to_cents(None) is None
    assert amount_to_cents(True) is None


def test_redact_secrets_masks_all_sensitive_values():
    """Verifica substituição de todos os segredos por [REDACTED]."""
    raw = "Auth failed for secret_abc with token tok_xyz and dbpass!"
    sanitized = redact_secrets(raw, ("secret_abc", "tok_xyz", "dbpass!", ""))
    assert "secret_abc" not in sanitized
    assert "tok_xyz" not in sanitized
    assert "dbpass!" not in sanitized
    assert sanitized.count("[REDACTED]") == 3


def test_select_credit_account_override_keyword_and_fallback():
    """Valida seleção da conta de crédito por override, palavra-chave e maior saldo."""
    accounts = [
        {"id": "acc-elite", "name": "Santander Elite", "number": "9999", "balance": 0},
        {"id": "acc-aa", "name": "AADVANTAGE MASTERCARD BLACK", "number": "7444", "balance": 1250.5},
    ]
    assert (
        select_credit_account(
            accounts,
            card_label="Santander AA",
            account_id_override="acc-elite",
        )["id"]
        == "acc-elite"
    )
    assert (
        select_credit_account(
            accounts,
            card_label="Santander AA",
            preferred_keywords=("aadvantage", "7444"),
        )["id"]
        == "acc-aa"
    )
    assert (
        select_credit_account(
            accounts,
            card_label="Santander AA",
            preferred_keywords=("nao-existe",),
        )["id"]
        == "acc-aa"
    )
    with pytest.raises(PluggySyncError):
        select_credit_account([], card_label="Santander AA")
    with pytest.raises(PluggySyncError):
        select_credit_account(accounts, card_label="Santander AA", account_id_override="inexistente")


@pytest.mark.asyncio
async def test_pluggy_client_auth_and_cursor_pagination():
    """Testa autenticação POST /auth e paginação por cursor em /v2/transactions."""
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        auth_route = mock.post("/auth").mock(
            return_value=httpx.Response(200, json={"apiKey": "live-api-key-999"})
        )
        # Registra rotas mais específicas antes da rota base (respx usa matching por subconjunto em params)
        tx_page_2 = mock.get("/v2/transactions", params={"accountId": "acc-1", "after": "cur1"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "t2"}], "next": "cur2"},
            )
        )
        tx_page_3 = mock.get("/v2/transactions", params={"accountId": "acc-1", "after": "cur2"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "t3"}], "next": None},
            )
        )
        tx_page_1 = mock.get("/v2/transactions", params={"accountId": "acc-1"}).mock(
            return_value=httpx.Response(
                200,
                json={"results": [{"id": "t1"}], "next": "/v2/transactions?accountId=acc-1&after=cur1"},
            )
        )

        async with PluggyClient(
            client_id="cid",
            client_secret="super-secret",
            retry_delay=0.0,
        ) as client:
            await client.authenticate()
            txs = await client.fetch_transactions("acc-1")

    assert auth_route.call_count == 1
    assert tx_page_1.call_count == 1
    assert tx_page_2.call_count == 1
    assert tx_page_3.call_count == 1
    assert tx_page_1.calls[0].request.headers["X-API-KEY"] == "live-api-key-999"
    assert [t["id"] for t in txs] == ["t1", "t2", "t3"]


@pytest.mark.asyncio
async def test_pluggy_client_stops_on_repeated_cursor_and_page_cap():
    """Garante proteção contra loop de cursor repetido e teto máximo de páginas."""
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "k1"}))
        # Loop de cursor repetido (registra rota com `after` antes da rota base)
        loop_route = mock.get("/v2/transactions", params={"accountId": "acc-loop", "after": "same-cur"}).mock(
            return_value=httpx.Response(200, json={"results": [{"id": "b"}], "next": "same-cur"})
        )
        mock.get("/v2/transactions", params={"accountId": "acc-loop"}).mock(
            return_value=httpx.Response(200, json={"results": [{"id": "a"}], "next": "same-cur"})
        )

        async with PluggyClient(
            client_id="cid",
            client_secret="csec",
            retry_delay=0.0,
            max_transaction_pages=10,
        ) as client:
            await client.authenticate()
            loop_txs = await client.fetch_transactions("acc-loop")

    assert loop_route.call_count == 1
    assert [t["id"] for t in loop_txs] == ["a", "b"]

    # Teto máximo de páginas (cap = 2)
    with respx.mock(base_url="https://api.pluggy.ai", assert_all_called=False) as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "k2"}))
        p2 = mock.get("/v2/transactions", params={"accountId": "acc-cap", "after": "c1"}).mock(
            return_value=httpx.Response(200, json={"results": [{"id": "p2"}], "next": "c2"})
        )
        p3 = mock.get("/v2/transactions", params={"accountId": "acc-cap", "after": "c2"}).mock(
            return_value=httpx.Response(200, json={"results": [{"id": "p3"}], "next": None})
        )
        p1 = mock.get("/v2/transactions", params={"accountId": "acc-cap"}).mock(
            return_value=httpx.Response(200, json={"results": [{"id": "p1"}], "next": "c1"})
        )

        async with PluggyClient(
            client_id="cid",
            client_secret="csec",
            retry_delay=0.0,
            max_transaction_pages=2,
        ) as client:
            await client.authenticate()
            cap_txs = await client.fetch_transactions("acc-cap")

    assert p1.call_count == 1
    assert p2.call_count == 1
    assert p3.call_count == 0
    assert [t["id"] for t in cap_txs] == ["p1", "p2"]


@pytest.mark.asyncio
async def test_pluggy_client_retries_transient_errors_and_never_retries_401_403():
    """Valida máx. 2 retries em 429/5xx/timeout e zero retry em 401/403 com redação de segredos."""
    # 401 no /auth não faz retry e mascara client_secret
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        auth_401 = mock.post("/auth").mock(
            return_value=httpx.Response(
                401,
                json={"message": "Invalid secret top-secret-value"},
            )
        )
        async with PluggyClient(
            client_id="cid",
            client_secret="top-secret-value",
            retry_delay=0.0,
            max_retries=2,
        ) as client:
            with pytest.raises(PluggySyncError) as exc_info:
                await client.authenticate()

    assert auth_401.call_count == 1
    assert exc_info.value.status_code == 401
    assert "top-secret-value" not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)

    # 403 em /accounts (consentimento expirado) não faz retry e mascara apiKey
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "api-secret-xyz"}))
        acc_403 = mock.get("/accounts", params={"itemId": "item-1", "type": "CREDIT"}).mock(
            return_value=httpx.Response(
                403,
                json={"message": "Consent expired for key api-secret-xyz"},
            )
        )
        async with PluggyClient(
            client_id="cid",
            client_secret="csec",
            retry_delay=0.0,
            max_retries=2,
        ) as client:
            await client.authenticate()
            with pytest.raises(PluggySyncError) as exc_info:
                await client.fetch_credit_accounts("item-1")

    assert acc_403.call_count == 1
    assert exc_info.value.status_code == 403
    assert "api-secret-xyz" not in str(exc_info.value)

    # 429 + 503 recuperando na 3ª tentativa (2 retries)
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "k-retry"}))
        flaky_route = mock.get("/bills", params={"accountId": "acc-1"}).mock(
            side_effect=[
                httpx.Response(429, json={"message": "Too many requests"}),
                httpx.Response(503, json={"message": "Upstream unavailable"}),
                httpx.Response(200, json={"results": [{"id": "b1", "dueDate": "2026-11-10"}]}),
            ]
        )
        async with PluggyClient(
            client_id="cid",
            client_secret="csec",
            retry_delay=0.0,
            max_retries=2,
        ) as client:
            await client.authenticate()
            bills = await client.fetch_bills("acc-1")

    assert flaky_route.call_count == 3
    assert len(bills) == 1

    # Timeout esgotando retries falha com PluggySyncError
    with respx.mock(base_url="https://api.pluggy.ai") as mock:
        mock.post("/auth").mock(return_value=httpx.Response(200, json={"apiKey": "k-to"}))
        timeout_route = mock.get("/bills", params={"accountId": "acc-to"}).mock(
            side_effect=httpx.ReadTimeout("timed out with csec-leak")
        )
        async with PluggyClient(
            client_id="cid",
            client_secret="csec-leak",
            retry_delay=0.0,
            max_retries=2,
        ) as client:
            await client.authenticate()
            with pytest.raises(PluggySyncError) as exc_info:
                await client.fetch_bills("acc-to")

    assert timeout_route.call_count == 3
    assert "csec-leak" not in str(exc_info.value)
