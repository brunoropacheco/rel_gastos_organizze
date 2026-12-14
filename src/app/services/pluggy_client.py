from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Iterable, Literal, Optional
from urllib.parse import urlsplit

import httpx

logger = logging.getLogger(__name__)

DEFAULT_PLUGGY_BASE_URL = "https://api.pluggy.ai"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_RETRY_DELAY_SECONDS = 0.5
MAX_TRANSACTION_PAGES = 50
MAX_BILLS_PAGES = 20
RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})

DEFAULT_STALE_THRESHOLD_HOURS: float = 24.0
HEALTHY_ITEM_STATUSES: frozenset[str] = frozenset({"UPDATED", "UPDATING"})
AUTH_ERROR_ITEM_STATUSES: frozenset[str] = frozenset(
    {
        "LOGIN_ERROR",
        "WAITING_USER_INPUT",
        "USER_INPUT_TIMEOUT",
        "CONSENT_EXPIRED",
    }
)
AUTH_ERROR_EXECUTION_STATUSES: frozenset[str] = frozenset(
    {
        "LOGIN_ERROR",
        "WAITING_USER_INPUT",
        "USER_INPUT_TIMEOUT",
        "INVALID_CREDENTIALS",
        "ACCOUNT_LOCKED",
        "CONSENT_EXPIRED",
    }
)
ERROR_EXECUTION_STATUSES: frozenset[str] = AUTH_ERROR_EXECUTION_STATUSES | frozenset(
    {
        "ERROR",
        "OUTDATED",
        "SITE_NOT_AVAILABLE",
        "CONNECTION_ERROR",
        "MERGE_ERROR",
    }
)


@dataclass(frozen=True)
class PluggyItemHealth:
    """Snapshot sanitizado da saúde de um item bancário no Meu Pluggy (sem `itemId`)."""

    card_key: str
    card_label: str
    status: str
    execution_status: Optional[str]
    last_updated_at: Optional[datetime]
    stale_hours: Optional[float]
    is_alert: bool
    alert_reason: Optional[Literal["auth_error", "stale", "unavailable"]]


def _parse_iso_utc(raw_value: Any) -> Optional[datetime]:
    """
    Converte uma data ISO-8601 da Pluggy para `datetime` timezone-aware em UTC.

    Args:
        raw_value: String ISO-8601, `datetime` ou `None`.

    Returns:
        Instância `datetime` em UTC ou `None` quando ausente/inválida.
    """
    if isinstance(raw_value, datetime):
        if raw_value.tzinfo is None:
            return raw_value.replace(tzinfo=timezone.utc)
        return raw_value.astimezone(timezone.utc)
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None
    cleaned = raw_value.strip()
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def evaluate_item_health(
    raw_item: dict[str, Any],
    *,
    card_key: str,
    card_label: str,
    now_utc: Optional[datetime] = None,
    stale_threshold_hours: float = DEFAULT_STALE_THRESHOLD_HOURS,
) -> PluggyItemHealth:
    """
    Classifica a saúde operacional de um item bancário a partir do payload de
    `GET /items/{itemId}`. Precedência: (1) `auth_error` -> (2) status ou
    `executionStatus` não saudável (`unavailable`) -> (3) `lastUpdatedAt`
    ausente/inválido (`unavailable`) -> (4) `stale_hours > stale_threshold_hours`
    (`stale`) -> (5) saudável.

    Args:
        raw_item: Dicionário JSON retornado por `GET /items/{itemId}`.
        card_key: Chave interna do cartão (`"santander_aa"` ou `"itau_azul"`).
        card_label: Rótulo amigável do cartão (`"Santander AA"` ou `"Itaú Azul"`).
        now_utc: Instante de referência UTC opcional para cálculo de atraso.
        stale_threshold_hours: Limite máximo de horas sem atualização (padrão `24.0`).

    Returns:
        Instância `PluggyItemHealth` classificada sem expor `itemId`.
    """
    ref_now = _parse_iso_utc(now_utc) or datetime.now(timezone.utc)
    status_val = str(raw_item.get("status") or "").strip().upper()
    raw_exec = raw_item.get("executionStatus")
    exec_val = str(raw_exec).strip().upper() if raw_exec is not None and str(raw_exec).strip() else None

    last_updated = _parse_iso_utc(raw_item.get("lastUpdatedAt"))
    stale_hours: Optional[float] = None
    if last_updated is not None:
        delta_hours = (ref_now - last_updated).total_seconds() / 3600.0
        stale_hours = round(max(0.0, delta_hours), 1)

    if status_val in AUTH_ERROR_ITEM_STATUSES or (exec_val in AUTH_ERROR_EXECUTION_STATUSES):
        return PluggyItemHealth(
            card_key=card_key,
            card_label=card_label,
            status=status_val or "UNKNOWN",
            execution_status=exec_val,
            last_updated_at=last_updated,
            stale_hours=stale_hours,
            is_alert=True,
            alert_reason="auth_error",
        )

    if (
        not status_val
        or status_val not in HEALTHY_ITEM_STATUSES
        or (exec_val in ERROR_EXECUTION_STATUSES)
    ):
        return PluggyItemHealth(
            card_key=card_key,
            card_label=card_label,
            status=status_val or "UNKNOWN",
            execution_status=exec_val,
            last_updated_at=last_updated,
            stale_hours=stale_hours,
            is_alert=True,
            alert_reason="unavailable",
        )

    if last_updated is None:
        return PluggyItemHealth(
            card_key=card_key,
            card_label=card_label,
            status=status_val,
            execution_status=exec_val,
            last_updated_at=None,
            stale_hours=None,
            is_alert=True,
            alert_reason="unavailable",
        )

    if stale_hours is not None and stale_hours > stale_threshold_hours:
        return PluggyItemHealth(
            card_key=card_key,
            card_label=card_label,
            status=status_val,
            execution_status=exec_val,
            last_updated_at=last_updated,
            stale_hours=stale_hours,
            is_alert=True,
            alert_reason="stale",
        )

    return PluggyItemHealth(
        card_key=card_key,
        card_label=card_label,
        status=status_val,
        execution_status=exec_val,
        last_updated_at=last_updated,
        stale_hours=stale_hours,
        is_alert=False,
        alert_reason=None,
    )


class PluggySyncError(Exception):
    """Erro operacional sanitizado durante comunicação com a API Meu Pluggy."""

    def __init__(self, message: str, *, status_code: Optional[int] = None) -> None:
        """
        Inicializa a exceção operacional da API Pluggy.

        Args:
            message: Mensagem sanitizada sem exposição de credenciais.
            status_code: Código HTTP associado ao erro, quando aplicável.

        Returns:
            None.
        """
        super().__init__(message)
        self.status_code = status_code


def extract_url_password(url: Optional[str]) -> str:
    """
    Extrai a senha embutida em uma URL de conexão (ex.: `DATABASE_URL`) para
    permitir sanitização defensiva de logs e exceções.

    Args:
        url: URL potencialmente contendo credenciais no formato `user:pass@host`.

    Returns:
        Senha extraída ou string vazia quando ausente.
    """
    if not url:
        return ""
    try:
        parsed = urlsplit(url)
        return parsed.password or ""
    except ValueError:
        return ""


def redact_secrets(text: str, secrets: Iterable[str]) -> str:
    """
    Remove qualquer ocorrência de segredos conhecidos de um texto antes de
    gravá-lo em logs ou propagá-lo em exceções.

    Args:
        text: Mensagem bruta potencialmente contendo segredos.
        secrets: Coleção de segredos que devem ser substituídos por `[REDACTED]`.

    Returns:
        Texto sanitizado sem exposição de credenciais.
    """
    sanitized = text
    for secret in secrets:
        if secret:
            sanitized = sanitized.replace(secret, "[REDACTED]")
    return sanitized


def amount_to_cents(value: Any) -> Optional[int]:
    """
    Converte um valor monetário numérico ou textual em centavos inteiros com
    arredondamento exato (`ROUND_HALF_UP`), preservando o sinal.

    Args:
        value: Valor retornado pela API Pluggy (`int`, `float`, `Decimal`, `str` ou `None`).

    Returns:
        Valor em centavos inteiros assinados, ou `None` se ausente ou inválido.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        decimal_value = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    cents = (decimal_value * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def extract_error_summary(response: httpx.Response, secrets: tuple[str, ...]) -> str:
    """
    Extrai um resumo curto e sanitizado de uma resposta HTTP de erro da API Pluggy.

    Args:
        response: Resposta HTTP com status >= 400 retornada pelo `httpx`.
        secrets: Tupla de segredos que devem ser redigidos se aparecerem na resposta.

    Returns:
        Descrição concisa contendo o status HTTP e o detalhe sanitizado.
    """
    detail = ""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            parts = [
                str(payload.get(field)).strip()
                for field in ("message", "codeDescription", "code", "error")
                if payload.get(field)
            ]
            detail = " | ".join(dict.fromkeys(parts))
    except ValueError:
        detail = response.text.strip()

    if len(detail) > 240:
        detail = f"{detail[:237]}..."

    detail = redact_secrets(detail, secrets)
    if detail:
        return f"HTTP {response.status_code}: {detail}"
    return f"HTTP {response.status_code}"


def select_credit_account(
    accounts: list[dict[str, Any]],
    *,
    card_label: str,
    account_id_override: Optional[str] = None,
    preferred_keywords: tuple[str, ...] = (),
) -> dict[str, Any]:
    """
    Seleciona a conta de cartão de crédito alvo de um item Pluggy usando override
    explícito, correspondência por palavras-chave/final do cartão ou maior saldo absoluto.

    Args:
        accounts: Lista de contas `type=CREDIT` retornadas pela API Pluggy.
        card_label: Rótulo legível do cartão (ex.: `"Santander AA"`).
        account_id_override: Identificador explícito opcional via variável de ambiente.
        preferred_keywords: Palavras-chave ou dígitos finais preferenciais para desempate.

    Returns:
        Dicionário da conta de crédito selecionada.

    Raises:
        PluggySyncError: Se não houver contas `CREDIT` ou o `account_id_override` não existir.
    """
    if not accounts:
        raise PluggySyncError(f"Nenhuma conta de crédito (type=CREDIT) encontrada para {card_label}.")

    if account_id_override:
        for acc in accounts:
            if str(acc.get("id") or "") == account_id_override:
                return acc
        available = ", ".join(str(acc.get("id") or "?") for acc in accounts)
        raise PluggySyncError(
            f"Conta '{account_id_override}' não encontrada em {card_label}. Disponíveis: {available}."
        )

    if len(accounts) == 1:
        return accounts[0]

    for keyword in preferred_keywords:
        kw = keyword.lower()
        matches = [
            acc
            for acc in accounts
            if kw
            in f"{acc.get('name') or ''} {acc.get('marketingName') or ''} {acc.get('number') or ''}".lower()
        ]
        if len(matches) == 1:
            return matches[0]

    # Evita selecionar cartões inativos zerados quando um mesmo banco retorna mais de uma conta.
    return max(accounts, key=lambda acc: abs(amount_to_cents(acc.get("balance")) or 0))


class PluggyClient:
    """
    Cliente HTTP assíncrono resiliente para autenticação e leitura de contas,
    faturas (`/bills`) e transações paginadas por cursor (`/v2/transactions`) na API Meu Pluggy.
    """

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        base_url: str = DEFAULT_PLUGGY_BASE_URL,
        http_client: Optional[httpx.AsyncClient] = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY_SECONDS,
        max_transaction_pages: int = MAX_TRANSACTION_PAGES,
        extra_secrets: tuple[str, ...] = (),
    ) -> None:
        """
        Inicializa o cliente assíncrono da API Meu Pluggy.

        Args:
            client_id: Identificador de cliente (`PLUGGY_CLIENT_ID`).
            client_secret: Segredo de cliente (`PLUGGY_CLIENT_SECRET`), nunca logado.
            base_url: URL base da API Pluggy (padrão `https://api.pluggy.ai`).
            http_client: Instância opcional de `httpx.AsyncClient` para reuso ou testes.
            timeout: Timeout em segundos das requisições HTTP.
            max_retries: Máximo de retries para erros transitórios (rede, timeout, 429, 5xx).
            retry_delay: Atraso base em segundos entre retries (backoff linear).
            max_transaction_pages: Limite máximo de páginas de cursor em `/v2/transactions`.
            extra_secrets: Segredos adicionais (ex.: senha do banco) para sanitização defensiva.

        Returns:
            None.
        """
        self._client_id = client_id
        self._client_secret = client_secret
        self._base_url = base_url.rstrip("/")
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=timeout)
        self._max_retries = max(0, max_retries)
        self._retry_delay = max(0.0, retry_delay)
        self._max_transaction_pages = max(1, max_transaction_pages)
        self._extra_secrets = tuple(s for s in extra_secrets if s)
        self._api_key: Optional[str] = None

    async def aclose(self) -> None:
        """
        Fecha o `httpx.AsyncClient` interno quando gerenciado por esta instância.

        Args:
            Nenhum.

        Returns:
            None.
        """
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> PluggyClient:
        """
        Permite uso do cliente em contexto assíncrono (`async with`).

        Args:
            Nenhum.

        Returns:
            A própria instância de `PluggyClient`.
        """
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """
        Garante fechamento do cliente HTTP ao sair do contexto assíncrono.

        Args:
            exc_type: Tipo da exceção, se houver.
            exc_val: Instância da exceção, se houver.
            exc_tb: Traceback da exceção, se houver.

        Returns:
            None.
        """
        await self.aclose()

    def _secrets(self) -> tuple[str, ...]:
        """
        Retorna todos os segredos conhecidos para mascaramento em logs e exceções.

        Args:
            Nenhum.

        Returns:
            Tupla de strings sensíveis ativas na sessão.
        """
        return (self._client_secret, self._api_key or "", *self._extra_secrets)

    def _is_retryable_status(self, status_code: int) -> bool:
        """
        Indica se um status HTTP de erro é transitório e elegível a retry.
        Nunca tenta novamente em erros de autenticação/autorização (`401`/`403`).

        Args:
            status_code: Código de status HTTP retornado pela API.

        Returns:
            `True` para `429` e `5xx`, `False` caso contrário.
        """
        return status_code in RETRYABLE_STATUS_CODES or 500 <= status_code < 600

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        authenticated: bool = True,
        extra_redact: tuple[str, ...] = (),
    ) -> Any:
        """
        Executa uma requisição HTTP na API Pluggy com retry limitado para falhas
        transitórias e sanitização estrita de segredos.

        Args:
            method: Método HTTP (`GET` ou `POST`).
            path: Caminho relativo ou URL completa (no caso de cursor `next`).
            params: Parâmetros de query opcionais.
            json_body: Corpo JSON opcional para `POST`.
            authenticated: Quando verdadeiro, inclui o cabeçalho `X-API-KEY`.
            extra_redact: Valores sensíveis adicionais (ex.: `item_id`) para mascarar
                em logs e exceções desta chamada.

        Returns:
            Estrutura Python decodificada do JSON retornado pela API.

        Raises:
            PluggySyncError: Em caso de erro de rede, timeout, HTTP >= 400 ou JSON inválido.
        """
        url = path if path.startswith(("http://", "https://")) else f"{self._base_url}{path}"
        headers: dict[str, str] = {"Accept": "application/json"}
        if authenticated:
            if not self._api_key:
                raise PluggySyncError("Cliente Pluggy não autenticado antes da chamada de API.")
            headers["X-API-KEY"] = self._api_key

        total_attempts = 1 + self._max_retries
        effective_secrets = (*self._secrets(), *(s for s in extra_redact if s))
        safe_path = redact_secrets(path, effective_secrets)

        for attempt in range(1, total_attempts + 1):
            try:
                response = await self._client.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                safe_error = redact_secrets(str(exc), effective_secrets)
                if attempt < total_attempts:
                    logger.warning(
                        "Erro transitório ao chamar %s %s (tentativa %d/%d): %s",
                        method,
                        safe_path,
                        attempt,
                        total_attempts,
                        safe_error,
                    )
                    if self._retry_delay > 0:
                        await asyncio.sleep(self._retry_delay * attempt)
                    continue
                raise PluggySyncError(
                    f"Erro de conexão ao chamar {method} {safe_path}: {safe_error}"
                ) from exc

            if response.status_code >= 400:
                summary = extract_error_summary(response, effective_secrets)
                if self._is_retryable_status(response.status_code) and attempt < total_attempts:
                    logger.warning(
                        "Resposta transitória da API Pluggy em %s %s (tentativa %d/%d): %s",
                        method,
                        safe_path,
                        attempt,
                        total_attempts,
                        summary,
                    )
                    if self._retry_delay > 0:
                        await asyncio.sleep(self._retry_delay * attempt)
                    continue
                raise PluggySyncError(
                    f"Erro da API Pluggy em {method} {safe_path}: {summary}",
                    status_code=response.status_code,
                )

            try:
                return response.json()
            except ValueError as exc:
                raise PluggySyncError(
                    f"Resposta inválida (não-JSON) da API Pluggy em {method} {safe_path}."
                ) from exc

        raise PluggySyncError(f"Falha inesperada ao chamar {method} {safe_path}.")

    async def authenticate(self) -> str:
        """
        Autentica via `POST /auth` e armazena internamente o token `apiKey`.

        Args:
            Nenhum.

        Returns:
            Token `apiKey` obtido da API Pluggy (uso interno; nunca logar).

        Raises:
            PluggySyncError: Se a autenticação falhar ou não retornar `apiKey` válido.
        """
        payload = await self._request_json(
            "POST",
            "/auth",
            json_body={
                "clientId": self._client_id,
                "clientSecret": self._client_secret,
            },
            authenticated=False,
        )
        api_key = payload.get("apiKey") if isinstance(payload, dict) else None
        if not isinstance(api_key, str) or not api_key.strip():
            raise PluggySyncError("Resposta de POST /auth não contém 'apiKey' válido.")
        self._api_key = api_key.strip()
        return self._api_key

    async def fetch_item(self, item_id: str) -> dict[str, Any]:
        """
        Consulta metadados operacionais de saúde de um item bancário (`GET /items/{item_id}`),
        mascarando defensivamente o `item_id` em eventuais logs e exceções.

        Args:
            item_id: Identificador do item bancário conectado no Meu Pluggy.

        Returns:
            Dicionário JSON contendo campos como `status`, `executionStatus` e `lastUpdatedAt`.

        Raises:
            PluggySyncError: Quando a API retorna erro ou payload inesperado.
        """
        payload = await self._request_json(
            "GET",
            f"/items/{item_id}",
            extra_redact=(item_id,),
        )
        if isinstance(payload, dict):
            return payload
        raise PluggySyncError("Resposta inesperada ao consultar saúde do item Pluggy.")

    async def fetch_credit_accounts(self, item_id: str) -> list[dict[str, Any]]:
        """
        Consulta todas as contas do tipo `CREDIT` vinculadas ao `item_id` informado.

        Args:
            item_id: Identificador do item bancário conectado no Meu Pluggy.

        Returns:
            Lista de dicionários representando contas de cartão de crédito.
        """
        payload = await self._request_json(
            "GET",
            "/accounts",
            params={"itemId": item_id, "type": "CREDIT"},
        )
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            results = payload.get("results", [])
            if isinstance(results, list):
                return [item for item in results if isinstance(item, dict)]
        return []

    async def fetch_bills(self, account_id: str) -> list[dict[str, Any]]:
        """
        Busca as faturas fechadas (`GET /bills`) de uma conta de crédito, paginando
        até o fim ou até o limite de segurança de páginas.

        Args:
            account_id: Identificador da conta de cartão de crédito na Pluggy.

        Returns:
            Lista de faturas retornadas pela API.
        """
        bills: list[dict[str, Any]] = []
        page = 1
        while page <= MAX_BILLS_PAGES:
            params: dict[str, Any] = {"accountId": account_id}
            if page > 1:
                params["page"] = page

            payload = await self._request_json("GET", "/bills", params=params)
            if isinstance(payload, list):
                bills.extend(item for item in payload if isinstance(item, dict))
                break

            if not isinstance(payload, dict):
                break

            results = payload.get("results", [])
            if isinstance(results, list):
                bills.extend(item for item in results if isinstance(item, dict))

            total_pages = payload.get("totalPages")
            if not isinstance(total_pages, int) or page >= total_pages:
                break
            page += 1

        return bills

    async def fetch_transactions(self, account_id: str) -> list[dict[str, Any]]:
        """
        Busca as páginas de `GET /v2/transactions` usando paginação por cursor (`next`),
        respeitando o teto de páginas e protegendo contra loops de cursor repetido.

        Args:
            account_id: Identificador da conta de cartão de crédito na Pluggy.

        Returns:
            Lista agregada de transações retornadas em todas as páginas lidas.
        """
        transactions: list[dict[str, Any]] = []
        next_path: Optional[str] = "/v2/transactions"
        params: Optional[dict[str, Any]] = {"accountId": account_id}
        seen_cursors: set[str] = set()
        pages_fetched = 0

        while next_path:
            if pages_fetched >= self._max_transaction_pages:
                logger.warning(
                    "Limite de %d páginas atingido em /v2/transactions para conta %s; interrompendo paginação.",
                    self._max_transaction_pages,
                    account_id,
                )
                break

            payload = await self._request_json("GET", next_path, params=params)
            pages_fetched += 1
            params = None  # Nas páginas seguintes, os parâmetros já acompanham o cursor `next`.

            if isinstance(payload, list):
                transactions.extend(item for item in payload if isinstance(item, dict))
                break

            if not isinstance(payload, dict):
                break

            results = payload.get("results", [])
            if isinstance(results, list):
                transactions.extend(item for item in results if isinstance(item, dict))

            raw_next = payload.get("next")
            if not isinstance(raw_next, str) or not raw_next.strip():
                break

            cursor_token = raw_next.strip()
            if cursor_token in seen_cursors:
                logger.warning(
                    "Cursor repetido detectado em /v2/transactions para conta %s; interrompendo paginação.",
                    account_id,
                )
                break
            seen_cursors.add(cursor_token)

            if cursor_token.startswith(("http://", "https://", "/")):
                next_path = cursor_token
            elif cursor_token.startswith("?"):
                next_path = f"/v2/transactions{cursor_token}"
            else:
                next_path = "/v2/transactions"
                params = {
                    "accountId": account_id,
                    "after": cursor_token,
                }

        return transactions
