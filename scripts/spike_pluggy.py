#!/usr/bin/env python3
"""Spike CLI somente leitura para validação da API do Meu Pluggy (Cartão Santander).

Autentica na API Pluggy, lista contas de crédito do item configurado, consulta
faturas (`/bills`) e transações paginadas (`/transactions`) e imprime um relatório
de diagnóstico focado em faturas, lançamentos `PENDING`/`billId=null` e compras
parceladas (`creditCardMetadata`).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import httpx

DEFAULT_BASE_URL = "https://api.pluggy.ai"
DEFAULT_DAYS = 90
DEFAULT_PAGE_SIZE = 500
DEFAULT_TIMEOUT_SECONDS = 30.0
REQUIRED_ENV_VARS = (
    "PLUGGY_CLIENT_ID",
    "PLUGGY_CLIENT_SECRET",
    "PLUGGY_ITEM_ID",
)
INSTALLMENT_TEXT_PATTERN = re.compile(
    r"(?:\bPARC(?:ELA)?\.?\s*\d{1,2}\s*/\s*\d{1,2}\b|\b\d{1,2}\s*/\s*(?:0?[2-9]|[1-9]\d)\b)",
    re.IGNORECASE,
)


class PluggySpikeError(Exception):
    """Erro operacional tratado do spike CLI sem exposição de segredos."""


@dataclass(frozen=True)
class PluggyConfig:
    """Credenciais e parâmetros de conexão carregados do ambiente ou `.env`."""

    client_id: str
    client_secret: str
    item_id: str
    base_url: str = DEFAULT_BASE_URL


def parse_env_file(env_path: Path) -> dict[str, str]:
    """Lê pares chave=valor de um arquivo `.env` usando apenas a biblioteca padrão.

    Args:
        env_path: Caminho para o arquivo `.env` local.

    Returns:
        Dicionário com as variáveis carregadas do arquivo. Retorna vazio se o
        arquivo não existir.

    Raises:
        PluggySpikeError: Se o arquivo existir mas não puder ser lido.
    """
    if not env_path.exists():
        return {}

    try:
        content = env_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PluggySpikeError(f"Não foi possível ler o arquivo de ambiente '{env_path}': {exc}") from exc

    parsed: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue

        key, raw_value = line.split("=", 1)
        key = key.strip()
        value = raw_value.strip()
        if not key:
            continue

        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].strip()

        parsed[key] = value

    return parsed


def load_config(env_file: Path, environ: dict[str, str] | None = None) -> PluggyConfig:
    """Carrega e valida credenciais Pluggy das variáveis de ambiente e de `.env`.

    Variáveis já definidas no ambiente têm precedência sobre o arquivo `.env`.

    Args:
        env_file: Caminho do arquivo `.env` a ser consultado como fallback.
        environ: Mapa opcional de variáveis de ambiente (padrão: `os.environ`).

    Returns:
        Instância de `PluggyConfig` com credenciais validadas.

    Raises:
        PluggySpikeError: Se alguma variável obrigatória estiver ausente ou vazia.
    """
    env_source = dict(os.environ) if environ is None else dict(environ)
    file_values = parse_env_file(env_file)

    resolved: dict[str, str] = {}
    missing: list[str] = []
    for var_name in REQUIRED_ENV_VARS:
        value = (env_source.get(var_name) or file_values.get(var_name) or "").strip()
        if not value:
            missing.append(var_name)
        else:
            resolved[var_name] = value

    if missing:
        missing_list = ", ".join(missing)
        raise PluggySpikeError(
            "Credenciais Pluggy ausentes. Configure as variáveis obrigatórias no ambiente "
            f"ou em '{env_file}': {missing_list}."
        )

    base_url = (
        env_source.get("PLUGGY_API_BASE_URL")
        or file_values.get("PLUGGY_API_BASE_URL")
        or DEFAULT_BASE_URL
    ).strip()

    return PluggyConfig(
        client_id=resolved["PLUGGY_CLIENT_ID"],
        client_secret=resolved["PLUGGY_CLIENT_SECRET"],
        item_id=resolved["PLUGGY_ITEM_ID"],
        base_url=base_url.rstrip("/"),
    )


def redact_secrets(text: str, secrets: tuple[str, ...]) -> str:
    """Remove ocorrências de segredos de uma string antes de exibi-la.

    Args:
        text: Texto potencialmente contendo mensagens de erro externas.
        secrets: Tupla de segredos que nunca devem ser exibidos.

    Returns:
        Texto sanitizado com segredos substituídos por `[REDACTED]`.
    """
    sanitized = text
    for secret in secrets:
        if secret:
            sanitized = sanitized.replace(secret, "[REDACTED]")
    return sanitized


def extract_error_summary(response: httpx.Response, secrets: tuple[str, ...]) -> str:
    """Extrai um resumo seguro de uma resposta HTTP de erro da API Pluggy.

    Args:
        response: Resposta HTTP retornada pelo `httpx`.
        secrets: Segredos que devem ser mascarados caso apareçam na resposta.

    Returns:
        Descrição concisa contendo o status HTTP e a mensagem resumida.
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


def amount_to_cents(value: Any) -> int | None:
    """Converte um valor monetário numérico/string em centavos inteiros com arredondamento exato.

    Args:
        value: Valor retornado pela API (int, float, Decimal, str ou None).

    Returns:
        Valor em centavos inteiros preservando o sinal, ou `None` se ausente/inválido.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        decimal_value = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    cents = (decimal_value * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def format_cents(cents: int | None, currency: str = "BRL", show_sign: bool = False) -> str:
    """Formata um valor em centavos inteiros para exibição legível no terminal.

    Args:
        cents: Valor em centavos inteiros ou `None`.
        currency: Código da moeda (padrão `BRL`).
        show_sign: Quando verdadeiro, prefixa `+` em valores positivos.

    Returns:
        String monetária formatada (ex.: `BRL +123,45` ou `-`).
    """
    if cents is None:
        return "-"
    sign = "-" if cents < 0 else ("+" if show_sign and cents > 0 else "")
    abs_cents = abs(cents)
    whole, frac = divmod(abs_cents, 100)
    whole_str = f"{whole:,}".replace(",", ".")
    return f"{currency} {sign}{whole_str},{frac:02d}"


def format_iso_date(raw_date: Any) -> str:
    """Formata uma data ISO-8601 da API Pluggy como `YYYY-MM-DD`.

    Args:
        raw_date: String ISO-8601 ou `None`.

    Returns:
        Data no formato `YYYY-MM-DD` ou `-` quando ausente.
    """
    if not raw_date or not isinstance(raw_date, str):
        return "-"
    return raw_date[:10]


def summarize_amounts(transactions: list[dict[str, Any]]) -> dict[str, int]:
    """Calcula contagem e somas em centavos separando lançamentos positivos e negativos.

    Args:
        transactions: Lista de transações brutas retornadas por `/transactions`.

    Returns:
        Dicionário com `count`, `positive_count`, `positive_cents`,
        `negative_count`, `negative_cents`, `zero_count` e `net_cents`.
    """
    positive_count = 0
    positive_cents = 0
    negative_count = 0
    negative_cents = 0
    zero_count = 0

    for tx in transactions:
        cents = amount_to_cents(tx.get("amount"))
        if cents is None or cents == 0:
            zero_count += 1
        elif cents > 0:
            positive_count += 1
            positive_cents += cents
        else:
            negative_count += 1
            negative_cents += cents

    return {
        "count": len(transactions),
        "positive_count": positive_count,
        "positive_cents": positive_cents,
        "negative_count": negative_count,
        "negative_cents": negative_cents,
        "zero_count": zero_count,
        "net_cents": positive_cents + negative_cents,
    }


def extract_credit_card_metadata(tx: dict[str, Any]) -> dict[str, Any]:
    """Extrai o dicionário `creditCardMetadata` de uma transação de forma segura.

    Args:
        tx: Dicionário de uma transação retornada pela Pluggy.

    Returns:
        Dicionário de metadados de cartão de crédito (vazio se ausente).
    """
    metadata = tx.get("creditCardMetadata")
    return metadata if isinstance(metadata, dict) else {}


def format_installment_label(metadata: dict[str, Any]) -> str:
    """Monta o rótulo de parcela (`X/Y`) a partir de `creditCardMetadata`.

    Args:
        metadata: Metadados `creditCardMetadata` da transação.

    Returns:
        Texto formatado como `2/10`, `?/10`, `2/?` ou `-` quando não parcelado.
    """
    inst_num = metadata.get("installmentNumber")
    total_inst = metadata.get("totalInstallments")
    if inst_num is None and total_inst is None:
        return "-"
    left = "?" if inst_num is None else str(inst_num)
    right = "?" if total_inst is None else str(total_inst)
    return f"{left}/{right}"


class PluggyApiClient:
    """Cliente HTTP somente leitura para os endpoints de diagnóstico da API Pluggy."""

    def __init__(
        self,
        config: PluggyConfig,
        http_client: httpx.Client | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        """Inicializa o cliente da API Pluggy.

        Args:
            config: Configuração contendo credenciais e `base_url`.
            http_client: Cliente `httpx.Client` opcional (útil para testes com mocks).
            timeout: Timeout padrão das requisições HTTP em segundos.

        Returns:
            None.
        """
        self._config = config
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=timeout)
        self._api_key: str | None = None

    def close(self) -> None:
        """Fecha o cliente HTTP interno quando gerenciado por esta instância.

        Args:
            Nenhum.

        Returns:
            None.
        """
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> PluggyApiClient:
        """Permite uso do cliente em bloco `with`.

        Args:
            Nenhum.

        Returns:
            A própria instância de `PluggyApiClient`.
        """
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Fecha o cliente HTTP ao sair do bloco `with`.

        Args:
            exc_type: Tipo da exceção, se houver.
            exc_val: Instância da exceção, se houver.
            exc_tb: Traceback da exceção, se houver.

        Returns:
            None.
        """
        self.close()

    def _secrets(self) -> tuple[str, ...]:
        """Retorna os segredos ativos para sanitização de mensagens de erro.

        Args:
            Nenhum.

        Returns:
            Tupla contendo `client_secret` e `api_key` (quando autenticado).
        """
        return (self._config.client_secret, self._api_key or "")

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        authenticated: bool = True,
    ) -> Any:
        """Executa uma requisição HTTP na API Pluggy e decodifica o JSON de resposta.

        Args:
            method: Método HTTP (`GET` ou `POST`).
            path: Caminho do endpoint (ex.: `/accounts`).
            params: Parâmetros de query opcionais.
            json_body: Corpo JSON opcional para requisições `POST`.
            authenticated: Indica se deve enviar o cabeçalho `X-API-KEY`.

        Returns:
            Objeto Python decodificado do JSON retornado pela API.

        Raises:
            PluggySpikeError: Em caso de erro de rede, status HTTP >= 400 ou JSON inválido.
        """
        url = path if path.startswith(("http://", "https://")) else f"{self._config.base_url}{path}"
        headers: dict[str, str] = {"Accept": "application/json"}
        if authenticated:
            if not self._api_key:
                raise PluggySpikeError("Cliente Pluggy não autenticado antes da chamada de API.")
            headers["X-API-KEY"] = self._api_key

        try:
            response = self._client.request(
                method,
                url,
                params=params,
                json=json_body,
                headers=headers,
            )
        except httpx.HTTPError as exc:
            safe_error = redact_secrets(str(exc), self._secrets())
            raise PluggySpikeError(f"Erro de conexão ao chamar {method} {path}: {safe_error}") from exc

        if response.status_code >= 400:
            summary = extract_error_summary(response, self._secrets())
            raise PluggySpikeError(f"Erro da API Pluggy em {method} {path}: {summary}")

        try:
            return response.json()
        except ValueError as exc:
            raise PluggySpikeError(f"Resposta inválida (não-JSON) em {method} {path}.") from exc

    def authenticate(self) -> None:
        """Autentica via `POST /auth` e armazena internamente o `apiKey`.

        Args:
            Nenhum.

        Returns:
            None.

        Raises:
            PluggySpikeError: Se a API não retornar um `apiKey` válido.
        """
        payload = self._request_json(
            "POST",
            "/auth",
            json_body={
                "clientId": self._config.client_id,
                "clientSecret": self._config.client_secret,
            },
            authenticated=False,
        )
        api_key = payload.get("apiKey") if isinstance(payload, dict) else None
        if not isinstance(api_key, str) or not api_key.strip():
            raise PluggySpikeError("Resposta de POST /auth não contém 'apiKey' válido.")
        self._api_key = api_key.strip()

    def fetch_credit_accounts(self) -> list[dict[str, Any]]:
        """Busca todas as contas do tipo `CREDIT` vinculadas ao `PLUGGY_ITEM_ID`.

        Args:
            Nenhum.

        Returns:
            Lista de contas de crédito retornadas por `GET /accounts`.
        """
        payload = self._request_json(
            "GET",
            "/accounts",
            params={"itemId": self._config.item_id, "type": "CREDIT"},
        )
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            results = payload.get("results", [])
            return [item for item in results if isinstance(item, dict)]
        return []

    def fetch_bills(self, account_id: str) -> list[dict[str, Any]]:
        """Busca todas as faturas (`GET /bills`) de uma conta de crédito, paginando se necessário.

        Args:
            account_id: Identificador da conta de crédito na Pluggy.

        Returns:
            Lista completa de faturas retornadas pela API.
        """
        bills: list[dict[str, Any]] = []
        page = 1
        while True:
            params: dict[str, Any] = {"accountId": account_id}
            if page > 1:
                params["page"] = page

            payload = self._request_json("GET", "/bills", params=params)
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

    def fetch_transactions(
        self,
        account_id: str,
        date_from: str,
    ) -> list[dict[str, Any]]:
        """Busca todas as páginas de `GET /v2/transactions` usando paginação por cursor (`next`).

        O endpoint `/v2/transactions` não aceita `limit`, `pageSize` ou `page`; a API
        retorna até 500 registros por página e fornece o cursor pronto em `next`.

        Args:
            account_id: Identificador da conta de crédito na Pluggy.
            date_from: Data inicial de referência (`YYYY-MM-DD`) para filtrar localmente
                quando não há vínculo com fatura recente.

        Returns:
            Lista agregada de todas as transações retornadas em todas as páginas.
        """
        transactions: list[dict[str, Any]] = []
        next_path: str | None = "/v2/transactions"
        params: dict[str, Any] | None = {
            "accountId": account_id,
        }
        seen_cursors: set[str] = set()

        while next_path:
            payload = self._request_json("GET", next_path, params=params)
            params = None  # Nas páginas seguintes, os parâmetros já vêm em `next`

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

        if not date_from:
            return transactions

        # Mantém lançamentos dentro da janela `date_from`, além de qualquer lançamento
        # PENDING ou com billId/parcela (pois parcelas antigas podem cair na fatura atual).
        filtered: list[dict[str, Any]] = []
        for tx in transactions:
            tx_date = format_iso_date(tx.get("date"))
            metadata = extract_credit_card_metadata(tx)
            status = str(tx.get("status") or "").upper()
            if (
                (tx_date != "-" and tx_date >= date_from)
                or status == "PENDING"
                or metadata.get("billId")
                or is_installment_transaction(tx)
            ):
                filtered.append(tx)
        return filtered


def select_credit_account(
    accounts: list[dict[str, Any]],
    requested_account_id: str | None,
) -> dict[str, Any]:
    """Seleciona a conta de crédito alvo com base em `--account-id` ou heurística Santander.

    Args:
        accounts: Lista de contas de crédito retornadas pela API Pluggy.
        requested_account_id: ID explícito informado via `--account-id`, se houver.

    Returns:
        Dicionário da conta de crédito selecionada.

    Raises:
        PluggySpikeError: Se não houver contas de crédito ou se `--account-id` não existir.
    """
    if not accounts:
        raise PluggySpikeError(
            "Nenhuma conta de crédito (type=CREDIT) encontrada para o PLUGGY_ITEM_ID informado."
        )

    if requested_account_id:
        for account in accounts:
            if str(account.get("id") or "") == requested_account_id:
                return account
        available_ids = ", ".join(str(acc.get("id") or "?") for acc in accounts)
        raise PluggySpikeError(
            f"Conta '{requested_account_id}' não encontrada entre as contas de crédito do item. "
            f"IDs disponíveis: {available_ids}."
        )

    if len(accounts) == 1:
        return accounts[0]

    santander_matches = [
        acc
        for acc in accounts
        if "santander"
        in f"{acc.get('name') or ''} {acc.get('marketingName') or ''}".lower()
    ]
    if len(santander_matches) == 1:
        return santander_matches[0]

    return accounts[0]


def is_installment_transaction(tx: dict[str, Any]) -> bool:
    """Verifica se a transação possui metadados explícitos de parcelamento.

    Args:
        tx: Dicionário da transação retornada pela Pluggy.

    Returns:
        `True` se `installmentNumber` ou `totalInstallments` estiver preenchido.
    """
    metadata = extract_credit_card_metadata(tx)
    return (
        metadata.get("installmentNumber") is not None
        or metadata.get("totalInstallments") is not None
    )


def has_installment_pattern_in_description(tx: dict[str, Any]) -> bool:
    """Identifica descrições que sugerem compra parcelada mesmo sem metadados estruturados.

    Args:
        tx: Dicionário da transação retornada pela Pluggy.

    Returns:
        `True` quando a descrição contém padrão textual sugestivo de parcela (`X/Y` ou `PARC`).
    """
    description = str(tx.get("description") or "")
    return bool(INSTALLMENT_TEXT_PATTERN.search(description))


def format_transaction_line(tx: dict[str, Any], include_bill_id: bool = False) -> str:
    """Formata uma linha resumida de transação para exibição nas tabelas do relatório.

    Args:
        tx: Dicionário da transação retornada pela Pluggy.
        include_bill_id: Quando verdadeiro, inclui o campo `billId` na linha.

    Returns:
        Linha formatada pronta para impressão no terminal.
    """
    date_str = format_iso_date(tx.get("date"))
    status = str(tx.get("status") or "-").upper()
    currency = str(tx.get("currencyCode") or "BRL")
    amount_str = format_cents(amount_to_cents(tx.get("amount")), currency=currency, show_sign=True)
    metadata = extract_credit_card_metadata(tx)
    inst_str = format_installment_label(metadata)
    category = str(tx.get("category") or "(sem categoria)")
    description = str(tx.get("description") or "(sem descrição)")
    bill_part = f" | billId={metadata.get('billId') or 'null'}" if include_bill_id else ""
    return (
        f"  - {date_str} | {status:<7} | {amount_str:>14} | parc={inst_str:<5}"
        f"{bill_part} | cat={category} | {description}"
    )


def build_diagnostic_report(
    *,
    accounts: list[dict[str, Any]],
    selected_account: dict[str, Any],
    bills: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    date_from: str,
    days: int,
) -> str:
    """Constrói o relatório de diagnóstico completo em texto para o terminal.

    Args:
        accounts: Lista de contas `CREDIT` encontradas no item.
        selected_account: Conta de crédito selecionada para consulta de `/bills` e `/transactions`.
        bills: Lista de faturas retornadas por `/bills`.
        transactions: Lista completa de transações retornadas por `/transactions`.
        date_from: Data inicial da janela consultada (`YYYY-MM-DD`).
        days: Quantidade de dias retroativos da janela consultada.

    Returns:
        Relatório formatado em múltiplas seções pronto para impressão.
    """
    lines: list[str] = []
    currency = str(selected_account.get("currencyCode") or "BRL")
    selected_id = str(selected_account.get("id") or "")

    lines.append("=" * 80)
    lines.append("SPIKE MEU PLUGGY — DIAGNÓSTICO DE FATURAS E PARCELAMENTOS")
    lines.append("=" * 80)
    lines.append(f"Janela consultada: a partir de {date_from} (últimos {days} dias)")
    lines.append(
        f"Conta selecionada: {selected_id} "
        f"({selected_account.get('name') or selected_account.get('marketingName') or 'sem nome'})"
    )
    if len(accounts) > 1:
        lines.append(
            "Nota: múltiplas contas de crédito encontradas; use --account-id <id> para inspecionar outra."
        )

    # 1. Contas de crédito
    lines.append("")
    lines.append("[1] CONTAS DE CRÉDITO (/accounts?type=CREDIT)")
    lines.append("-" * 80)
    for acc in accounts:
        acc_id = str(acc.get("id") or "-")
        marker = "*" if acc_id == selected_id else " "
        acc_currency = str(acc.get("currencyCode") or "BRL")
        credit_data = acc.get("creditData") if isinstance(acc.get("creditData"), dict) else {}
        balance_str = format_cents(amount_to_cents(acc.get("balance")), currency=acc_currency, show_sign=True)
        close_date = format_iso_date(credit_data.get("balanceCloseDate"))
        due_date = format_iso_date(credit_data.get("balanceDueDate"))
        brand = credit_data.get("brand") or "-"
        level = credit_data.get("level") or "-"
        lines.append(
            f"{marker} id={acc_id} | nome={acc.get('name') or '-'} | "
            f"final={acc.get('number') or '-'} | saldo={balance_str} | "
            f"bandeira={brand}/{level} | fechamento={close_date} | vencimento={due_date}"
        )

    # Mapeamento auxiliar de bills
    sorted_bills = sorted(
        bills,
        key=lambda item: str(item.get("dueDate") or ""),
        reverse=True,
    )
    bills_by_id: dict[str, dict[str, Any]] = {
        str(bill.get("id")): bill for bill in sorted_bills if bill.get("id") is not None
    }

    txs_by_bill: dict[str, list[dict[str, Any]]] = defaultdict(list)
    txs_without_bill: list[dict[str, Any]] = []
    txs_pending: list[dict[str, Any]] = []

    for tx in transactions:
        metadata = extract_credit_card_metadata(tx)
        bill_id = metadata.get("billId")
        status = str(tx.get("status") or "").upper()
        if bill_id:
            txs_by_bill[str(bill_id)].append(tx)
        else:
            txs_without_bill.append(tx)
        if status == "PENDING":
            txs_pending.append(tx)

    # 2. Tabela de faturas (/bills)
    lines.append("")
    lines.append("[2] FATURAS RETORNADAS POR /bills")
    lines.append("-" * 80)
    if not sorted_bills:
        lines.append(
            "Nenhuma fatura retornada em /bills. Verifique o bloco [3B] (billId=null / PENDING)."
        )
    else:
        lines.append(
            f"{'billId':<38} | {'dueDate':<10} | {'totalAmount (/bills)':>20} | "
            f"{'txs':>4} | {'soma txs (líq.)':>18}"
        )
        lines.append("-" * 102)
        for bill in sorted_bills:
            bill_id = str(bill.get("id") or "-")
            due_date = format_iso_date(bill.get("dueDate"))
            bill_currency = str(bill.get("totalAmountCurrencyCode") or currency)
            bill_total_cents = amount_to_cents(bill.get("totalAmount"))
            linked_txs = txs_by_bill.get(bill_id, [])
            linked_summary = summarize_amounts(linked_txs)
            lines.append(
                f"{bill_id:<38} | {due_date:<10} | "
                f"{format_cents(bill_total_cents, currency=bill_currency, show_sign=True):>20} | "
                f"{linked_summary['count']:>4} | "
                f"{format_cents(linked_summary['net_cents'], currency=bill_currency, show_sign=True):>18}"
            )

    # 3. Resumo geral de sinais e agrupamento por billId + bloco billId=null/PENDING
    overall = summarize_amounts(transactions)
    lines.append("")
    lines.append("[3] TRANSAÇÕES POR FATURA (billId) E BLOCO PENDING / billId=null")
    lines.append("-" * 80)
    lines.append(
        "Convenção de sinais observada em /transactions "
        f"(total={overall['count']} lançamentos):"
    )
    lines.append(
        f"  Positivos (+): {overall['positive_count']} lançamento(s) | "
        f"soma = {format_cents(overall['positive_cents'], currency=currency, show_sign=True)}"
    )
    lines.append(
        f"  Negativos (-): {overall['negative_count']} lançamento(s) | "
        f"soma = {format_cents(overall['negative_cents'], currency=currency, show_sign=True)}"
    )
    lines.append(
        f"  Soma líquida : {format_cents(overall['net_cents'], currency=currency, show_sign=True)} "
        "(atenção: confira se compras vêm positivas e pagamentos/estornos negativos)"
    )

    # 3A. Agrupadas por billId
    lines.append("")
    lines.append("[3A] Agrupamento por billId")
    ordered_bill_ids: list[str] = [str(b.get("id")) for b in sorted_bills if b.get("id") is not None]
    for extra_bill_id in sorted(txs_by_bill.keys()):
        if extra_bill_id not in ordered_bill_ids:
            ordered_bill_ids.append(extra_bill_id)

    any_linked_bill = False
    for bill_id in ordered_bill_ids:
        group = txs_by_bill.get(bill_id, [])
        if not group:
            continue
        any_linked_bill = True
        bill_info = bills_by_id.get(bill_id)
        due_date = format_iso_date(bill_info.get("dueDate")) if bill_info else "desconhecida (fora de /bills)"
        bill_currency = str((bill_info or {}).get("totalAmountCurrencyCode") or currency)
        bill_total_cents = amount_to_cents(bill_info.get("totalAmount")) if bill_info else None
        summary = summarize_amounts(group)

        header = (
            f"\nFatura billId={bill_id} | dueDate={due_date} | "
            f"txs={summary['count']} | "
            f"pos={format_cents(summary['positive_cents'], currency=bill_currency, show_sign=True)} ({summary['positive_count']}) | "
            f"neg={format_cents(summary['negative_cents'], currency=bill_currency, show_sign=True)} ({summary['negative_count']}) | "
            f"líquido={format_cents(summary['net_cents'], currency=bill_currency, show_sign=True)}"
        )
        lines.append(header)
        if bill_total_cents is not None:
            diff_cents = summary["net_cents"] - bill_total_cents
            lines.append(
                f"  Comparação com /bills.totalAmount: "
                f"bill={format_cents(bill_total_cents, currency=bill_currency, show_sign=True)} | "
                f"diferença (líquido - bill)={format_cents(diff_cents, currency=bill_currency, show_sign=True)}"
            )
        for tx in sorted(group, key=lambda item: str(item.get("date") or ""), reverse=True):
            lines.append(format_transaction_line(tx, include_bill_id=False))

    if not any_linked_bill:
        lines.append("  Nenhuma transação com billId preenchido na janela consultada.")

    # 3B. Bloco separado: billId=null e/ou PENDING
    lines.append("")
    lines.append("[3B] Bloco separado: billId = null e/ou status = PENDING")
    without_bill_summary = summarize_amounts(txs_without_bill)
    pending_summary = summarize_amounts(txs_pending)
    pending_without_bill = [
        tx for tx in txs_without_bill if str(tx.get("status") or "").upper() == "PENDING"
    ]
    posted_without_bill = [
        tx for tx in txs_without_bill if str(tx.get("status") or "").upper() != "PENDING"
    ]
    pending_with_bill = [
        tx for tx in txs_pending if extract_credit_card_metadata(tx).get("billId")
    ]

    lines.append(
        f"  Sem billId (billId=null): {without_bill_summary['count']} lançamento(s) "
        f"[PENDING={len(pending_without_bill)}, outros={len(posted_without_bill)}] | "
        f"pos={format_cents(without_bill_summary['positive_cents'], currency=currency, show_sign=True)} | "
        f"neg={format_cents(without_bill_summary['negative_cents'], currency=currency, show_sign=True)} | "
        f"líquido={format_cents(without_bill_summary['net_cents'], currency=currency, show_sign=True)}"
    )
    lines.append(
        f"  Status PENDING (total)  : {pending_summary['count']} lançamento(s) "
        f"[com billId={len(pending_with_bill)}, sem billId={len(pending_without_bill)}] | "
        f"líquido={format_cents(pending_summary['net_cents'], currency=currency, show_sign=True)}"
    )

    seen_ids: set[int] = set()
    special_txs: list[dict[str, Any]] = []
    for tx in txs_without_bill + pending_with_bill:
        obj_id = id(tx)
        if obj_id not in seen_ids:
            seen_ids.add(obj_id)
            special_txs.append(tx)

    if not special_txs:
        lines.append("  Nenhum lançamento com billId=null ou status=PENDING encontrado.")
    else:
        for tx in sorted(special_txs, key=lambda item: str(item.get("date") or ""), reverse=True):
            lines.append(format_transaction_line(tx, include_bill_id=True))

    # 4. Seção dedicada de compras parceladas
    lines.append("")
    lines.append("[4] COMPRAS PARCELADAS (creditCardMetadata)")
    lines.append("-" * 80)
    installment_txs = [tx for tx in transactions if is_installment_transaction(tx)]
    suspect_without_metadata = [
        tx
        for tx in transactions
        if not is_installment_transaction(tx) and has_installment_pattern_in_description(tx)
    ]

    if not installment_txs:
        lines.append(
            "ALERTA: Nenhuma transação retornou creditCardMetadata.installmentNumber ou totalInstallments."
        )
    else:
        with_bill_count = sum(
            1 for tx in installment_txs if extract_credit_card_metadata(tx).get("billId")
        )
        full_amount_alerts = 0
        incomplete_meta_alerts = 0

        lines.append(
            f"Total de lançamentos com metadados de parcelamento: {len(installment_txs)} "
            f"(com billId={with_bill_count}, sem billId={len(installment_txs) - with_bill_count})"
        )
        for tx in sorted(installment_txs, key=lambda item: str(item.get("date") or ""), reverse=True):
            metadata = extract_credit_card_metadata(tx)
            inst_num = metadata.get("installmentNumber")
            total_inst = metadata.get("totalInstallments")
            tx_currency = str(tx.get("currencyCode") or currency)
            tx_cents = amount_to_cents(tx.get("amount"))
            total_cents = amount_to_cents(metadata.get("totalAmount"))
            bill_id = metadata.get("billId")
            due_date = (
                format_iso_date(bills_by_id[str(bill_id)].get("dueDate"))
                if bill_id and str(bill_id) in bills_by_id
                else "-"
            )
            flags: list[str] = []
            if inst_num is None or total_inst is None:
                incomplete_meta_alerts += 1
                flags.append("ALERTA:metadado_incompleto")
            if (
                isinstance(total_inst, int)
                and not isinstance(total_inst, bool)
                and total_inst > 1
                and tx_cents is not None
                and total_cents is not None
                and abs(tx_cents) == abs(total_cents)
            ):
                full_amount_alerts += 1
                flags.append("ALERTA:amount==totalAmount")

            flag_suffix = f" | {' '.join(flags)}" if flags else ""
            lines.append(
                f"  - {format_iso_date(tx.get('date'))} | "
                f"parc={format_installment_label(metadata):<5} | "
                f"amount={format_cents(tx_cents, currency=tx_currency, show_sign=True):>14} | "
                f"totalAmount={format_cents(total_cents, currency=tx_currency, show_sign=True):>14} | "
                f"billId={bill_id or 'null'} (due={due_date}) | "
                f"status={str(tx.get('status') or '-').upper()} | "
                f"{tx.get('description') or '(sem descrição)'}{flag_suffix}"
            )

        if full_amount_alerts:
            lines.append(
                f"  [!] Atenção: {full_amount_alerts} lançamento(s) parcelado(s) vieram com "
                "abs(amount) == abs(totalAmount) (verificar critério de descarte)."
            )
        if incomplete_meta_alerts:
            lines.append(
                f"  [!] Atenção: {incomplete_meta_alerts} lançamento(s) com "
                "installmentNumber/totalInstallments incompleto."
            )

    if suspect_without_metadata:
        lines.append("")
        lines.append(
            f"  [!] Possíveis parcelamentos na descrição SEM creditCardMetadata "
            f"({len(suspect_without_metadata)}):"
        )
        for tx in suspect_without_metadata[:10]:
            lines.append(format_transaction_line(tx, include_bill_id=True))

    # 5. Amostra de categorias e descrições
    lines.append("")
    lines.append("[5] AMOSTRA DE CATEGORIAS E DESCRIÇÕES")
    lines.append("-" * 80)
    if not transactions:
        lines.append("Nenhuma transação retornada na janela consultada.")
    else:
        category_counts: Counter[str] = Counter()
        category_samples: dict[str, list[str]] = defaultdict(list)
        for tx in transactions:
            cat = str(tx.get("category") or "(sem categoria)")
            desc = str(tx.get("description") or "(sem descrição)")
            category_counts[cat] += 1
            if desc not in category_samples[cat] and len(category_samples[cat]) < 3:
                category_samples[cat].append(desc)

        for cat, count in category_counts.most_common(20):
            samples = "; ".join(category_samples[cat])
            lines.append(f"  - {cat:<30} ({count:>3}x) | exemplos: {samples}")

    lines.append("")
    lines.append("=" * 80)
    return "\n".join(lines)


def dump_raw_json(
    output_path: Path,
    *,
    accounts: list[dict[str, Any]],
    bills: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    selected_account_id: str,
    date_from: str,
    days: int,
) -> None:
    """Grava os payloads brutos de diagnóstico em JSON sem incluir credenciais.

    Args:
        output_path: Caminho do arquivo JSON de destino.
        accounts: Contas de crédito retornadas por `/accounts`.
        bills: Faturas retornadas por `/bills`.
        transactions: Transações agregadas retornadas por `/transactions`.
        selected_account_id: ID da conta selecionada.
        date_from: Data inicial da janela consultada (`YYYY-MM-DD`).
        days: Quantidade de dias retroativos da consulta.

    Returns:
        None.

    Raises:
        PluggySpikeError: Se ocorrer erro ao gravar o arquivo de saída.
    """
    payload = {
        "metadata": {
            "generatedAt": datetime.now(UTC).isoformat(),
            "days": days,
            "from": date_from,
            "selectedAccountId": selected_account_id,
        },
        "accounts": accounts,
        "bills": bills,
        "transactions": transactions,
    }
    try:
        output_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise PluggySpikeError(f"Erro ao gravar JSON em '{output_path}': {exc}") from exc


def build_argument_parser() -> argparse.ArgumentParser:
    """Constrói o parser de argumentos da CLI do spike Pluggy.

    Args:
        Nenhum.

    Returns:
        Instância configurada de `argparse.ArgumentParser`.
    """
    parser = argparse.ArgumentParser(
        prog="spike_pluggy.py",
        description=(
            "Spike CLI somente leitura para validar faturas (/bills), lançamentos "
            "PENDING/billId=null e compras parceladas na API do Meu Pluggy."
        ),
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"Janela retroativa em dias para consultar /transactions (padrão: {DEFAULT_DAYS}).",
    )
    parser.add_argument(
        "--account-id",
        type=str,
        default=None,
        help="ID específico da conta de crédito a inspecionar (opcional).",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Caminho para o arquivo .env local com variáveis PLUGGY_* (padrão: .env).",
    )
    parser.add_argument(
        "--dump-json",
        type=Path,
        default=None,
        help="Caminho opcional para salvar o retorno bruto (accounts, bills, transactions) em JSON.",
    )
    return parser


def run_diagnostic(
    config: PluggyConfig,
    *,
    days: int = DEFAULT_DAYS,
    account_id: str | None = None,
    dump_json_path: Path | None = None,
    http_client: httpx.Client | None = None,
    reference_date: datetime | None = None,
) -> dict[str, Any]:
    """Executa o fluxo completo de consulta à API Pluggy e monta o relatório de diagnóstico.

    Args:
        config: Credenciais e URL base da API Pluggy.
        days: Quantidade de dias retroativos para consulta em `/transactions`.
        account_id: ID opcional da conta de crédito desejada.
        dump_json_path: Caminho opcional para exportar os dados brutos em JSON.
        http_client: Cliente `httpx.Client` opcional para injeção em testes.
        reference_date: Data/hora de referência UTC opcional para cálculo de `from`.

    Returns:
        Dicionário contendo `report`, `accounts`, `selected_account`, `bills`,
        `transactions` e `date_from`.

    Raises:
        PluggySpikeError: Em caso de parâmetro inválido, erro HTTP ou erro de escrita.
    """
    if days < 1:
        raise PluggySpikeError("O parâmetro --days deve ser maior ou igual a 1.")

    now_utc = reference_date or datetime.now(UTC)
    date_from = (now_utc.date() - timedelta(days=days)).isoformat()

    with PluggyApiClient(config=config, http_client=http_client) as api:
        api.authenticate()
        accounts = api.fetch_credit_accounts()
        selected_account = select_credit_account(accounts, requested_account_id=account_id)
        selected_id = str(selected_account.get("id") or "")
        bills = api.fetch_bills(selected_id)
        transactions = api.fetch_transactions(selected_id, date_from=date_from)

    report = build_diagnostic_report(
        accounts=accounts,
        selected_account=selected_account,
        bills=bills,
        transactions=transactions,
        date_from=date_from,
        days=days,
    )

    if dump_json_path is not None:
        dump_raw_json(
            dump_json_path,
            accounts=accounts,
            bills=bills,
            transactions=transactions,
            selected_account_id=selected_id,
            date_from=date_from,
            days=days,
        )

    return {
        "report": report,
        "accounts": accounts,
        "selected_account": selected_account,
        "bills": bills,
        "transactions": transactions,
        "date_from": date_from,
    }


def main(
    argv: list[str] | None = None,
    *,
    http_client: httpx.Client | None = None,
    environ: dict[str, str] | None = None,
) -> int:
    """Ponto de entrada da CLI do spike Pluggy.

    Args:
        argv: Lista opcional de argumentos da linha de comando.
        http_client: Cliente `httpx.Client` opcional para execução com mocks.
        environ: Dicionário opcional de variáveis de ambiente.

    Returns:
        Código de saída do processo (`0` em sucesso, `1` em erro operacional).
    """
    parser = build_argument_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(env_file=args.env_file, environ=environ)
        result = run_diagnostic(
            config=config,
            days=args.days,
            account_id=args.account_id,
            dump_json_path=args.dump_json,
            http_client=http_client,
        )
    except PluggySpikeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print(result["report"])
    if args.dump_json is not None:
        print(f"\nJSON bruto salvo em: {args.dump_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
