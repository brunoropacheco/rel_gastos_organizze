#!/usr/bin/env python3
"""Consulta os dois cartões no Meu Pluggy e organiza a próxima fatura por categoria.

Reutiliza o cliente somente leitura de `scripts/spike_pluggy.py`, aplica as regras
específicas descobertas para Santander AA (projeção de parcelas da última fatura
fechada e filtro de fantasmas `0001-01`) e Itaú Azul (filtro de parcelas de meses
futuros por `billForecastDate`), e consolida a próxima fatura agrupada por categoria
com comparativo frente aos limites mensais de `FALLBACK_LIMITS`.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.spike_pluggy import (  # noqa: E402
    DEFAULT_BASE_URL,
    PluggyApiClient,
    PluggyConfig,
    PluggySpikeError,
    amount_to_cents,
    extract_credit_card_metadata,
    format_cents,
    format_iso_date,
    parse_env_file,
)

# 17 categorias oficiais e limites mensais padrão em centavos (espelho de FALLBACK_LIMITS).
FALLBACK_LIMITS_CENTS: dict[str, int] = {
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
    "viagem": 260000,
}

# Mapeamento das categorias em inglês da API Pluggy para as 17 categorias do projeto.
PLUGGY_CATEGORY_MAP: dict[str, str] = {
    "groceries": "alimentacao_casa",
    "supermarkets": "alimentacao_casa",
    "credit card fees": "anuidade",
    "bank fees": "anuidade",
    "digital services": "assinaturas",
    "telecommunications": "assinaturas",
    "internet": "assinaturas",
    "streaming": "assinaturas",
    "personal care": "beleza",
    "beauty": "beleza",
    "houseware": "casa",
    "home improvement": "casa",
    "utilities": "casa",
    "housing": "casa",
    "shopping": "compras",
    "clothing": "compras",
    "electronics": "compras",
    "pet supplies and vet": "compras",
    "food delivery": "delivery",
    "eating out": "diversao-comida",
    "restaurants": "diversao-comida",
    "coffee shops": "diversao-comida",
    "bars and nightlife": "diversao-comida",
    "entertainment": "diversao-lazer",
    "leisure": "diversao-lazer",
    "cinema, theater and concerts": "diversao-lazer",
    "gambling": "diversao-lazer",
    "education": "educacao",
    "bookstores": "educacao",
    "sports goods": "esporte",
    "gyms and fitness centers": "esporte",
    "pharmacy": "saude",
    "healthcare": "saude",
    "hospital clinics and labs": "saude",
    "insurance": "seguro_carro",
    "taxi and ride-hailing": "transp(ub+gas+vel+ccr)",
    "gas stations": "transp(ub+gas+vel+ccr)",
    "parking": "transp(ub+gas+vel+ccr)",
    "tolls and in vehicle payment": "transp(ub+gas+vel+ccr)",
    "public transportation": "transp(ub+gas+vel+ccr)",
    "automotive": "transp(ub+gas+vel+ccr)",
    "airport and airlines": "viagem",
    "travel": "viagem",
    "lodging": "viagem",
    "hotels": "viagem",
}

# Regras auxiliares por palavra-chave na descrição (aplicadas antes do mapa genérico Pluggy).
DESCRIPTION_CATEGORY_RULES: tuple[tuple[str, str], ...] = (
    ("anuidade", "anuidade"),
    ("mensalidade - plano do cartao", "anuidade"),
    ("mensalidade - plano do cartão", "anuidade"),
    ("spotify", "assinaturas"),
    ("netflix", "assinaturas"),
    ("google*one", "assinaturas"),
    ("assinatura", "assinaturas"),
    ("99food", "delivery"),
    ("ifood", "delivery"),
    ("rappi", "delivery"),
    ("uber", "transp(ub+gas+vel+ccr)"),
    ("99*", "transp(ub+gas+vel+ccr)"),
    ("sem parar", "transp(ub+gas+vel+ccr)"),
    ("veloe", "transp(ub+gas+vel+ccr)"),
    ("mapfre", "seguro_carro"),
    ("drogaria", "saude"),
    ("farmacia", "saude"),
    ("farmácia", "saude"),
    ("d or", "saude"),
    ("leroy merlin", "casa"),
    ("latam", "viagem"),
    ("american air", "viagem"),
    ("azul linhas", "viagem"),
    ("booking", "viagem"),
)

PAYMENT_DESCRIPTION_PATTERNS: tuple[str, ...] = (
    "pagamento de fatura",
    "pagamento com saldo",
    "deb._autom._de_fatura",
    "deb autom de fatura",
)

INSTALLMENT_SUFFIX_PATTERN = re.compile(r"\s*\d{1,2}\s*/\s*\d{1,2}\s*$")


@dataclass(frozen=True)
class CardEnvConfig:
    """Configuração carregada do ambiente para um cartão conectado no Meu Pluggy."""

    key: str
    label: str
    item_id: str
    account_id: str | None
    preferred_keywords: tuple[str, ...]


@dataclass(frozen=True)
class NormalizedInvoiceItem:
    """Lançamento normalizado pertencente à próxima fatura de um cartão."""

    card_label: str
    date: str
    description: str
    amount_cents: int
    project_category: str
    pluggy_category: str
    installment_number: int | None
    total_installments: int | None
    projected: bool


@dataclass(frozen=True)
class CardNextInvoiceResult:
    """Resultado consolidado da próxima fatura para um cartão específico."""

    card_label: str
    account_id: str
    account_name: str
    last_closed_due_date: str
    target_month: str
    items: list[NormalizedInvoiceItem]
    posted_cents: int
    projected_cents: int
    future_skipped_count: int
    phantom_skipped_count: int
    payment_skipped_count: int


def load_multi_card_config(
    env_file: Path,
    *,
    only: str | None = None,
    environ: dict[str, str] | None = None,
) -> tuple[str, str, str, list[CardEnvConfig]]:
    """Carrega credenciais Pluggy e `Item ID`s dos cartões a partir do ambiente ou `.env`.

    Args:
        env_file: Caminho do arquivo `.env` usado como fallback.
        only: Filtro opcional (`santander` ou `itau`) para consultar apenas um cartão.
        environ: Dicionário opcional de variáveis de ambiente (padrão: `os.environ`).

    Returns:
        Tupla `(client_id, client_secret, base_url, cards)`.

    Raises:
        PluggySpikeError: Se alguma variável obrigatória estiver ausente.
    """
    env_source = dict(os.environ) if environ is None else dict(environ)
    file_values = parse_env_file(env_file)

    def read_var(name: str) -> str:
        """Lê uma variável priorizando `os.environ` sobre `.env`.

        Args:
            name: Nome da variável de ambiente.

        Returns:
            Valor sem espaços nas pontas ou string vazia.
        """
        return (env_source.get(name) or file_values.get(name) or "").strip()

    missing: list[str] = []
    client_id = read_var("PLUGGY_CLIENT_ID")
    client_secret = read_var("PLUGGY_CLIENT_SECRET")
    if not client_id:
        missing.append("PLUGGY_CLIENT_ID")
    if not client_secret:
        missing.append("PLUGGY_CLIENT_SECRET")

    specs = [
        (
            "santander",
            "Santander AA",
            "PLUGGY_ITEM_ID_SANTANDER",
            "PLUGGY_ACCOUNT_ID_SANTANDER",
            ("aadvantage", "black"),
        ),
        (
            "itau",
            "Itaú Azul",
            "PLUGGY_ITEM_ID_ITAU",
            "PLUGGY_ACCOUNT_ID_ITAU",
            ("azul", "infinite"),
        ),
    ]

    cards: list[CardEnvConfig] = []
    for key, label, item_var, account_var, keywords in specs:
        if only and only != key:
            continue
        item_id = read_var(item_var)
        if not item_id:
            missing.append(item_var)
            continue
        account_id = read_var(account_var) or None
        cards.append(
            CardEnvConfig(
                key=key,
                label=label,
                item_id=item_id,
                account_id=account_id,
                preferred_keywords=keywords,
            )
        )

    if missing:
        missing_str = ", ".join(missing)
        raise PluggySpikeError(
            "Variáveis de ambiente ausentes. Configure no ambiente ou em "
            f"'{env_file}': {missing_str}."
        )

    base_url = (read_var("PLUGGY_API_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    return client_id, client_secret, base_url, cards


def select_card_account(
    accounts: list[dict[str, Any]],
    card: CardEnvConfig,
) -> dict[str, Any]:
    """Seleciona a conta de crédito correta de um item (ex.: Santander AA vs Elite zerado).

    Args:
        accounts: Lista de contas `CREDIT` retornadas pela API Pluggy para o item.
        card: Configuração do cartão contendo `account_id` opcional e palavras-chave.

    Returns:
        Dicionário da conta de crédito selecionada.

    Raises:
        PluggySpikeError: Se nenhuma conta `CREDIT` existir ou se `account_id` não bater.
    """
    if not accounts:
        raise PluggySpikeError(f"Nenhuma conta de crédito encontrada para {card.label}.")

    if card.account_id:
        for acc in accounts:
            if str(acc.get("id") or "") == card.account_id:
                return acc
        available = ", ".join(str(acc.get("id") or "?") for acc in accounts)
        raise PluggySpikeError(
            f"Conta '{card.account_id}' não encontrada em {card.label}. Disponíveis: {available}."
        )

    if len(accounts) == 1:
        return accounts[0]

    for keyword in card.preferred_keywords:
        matches = [
            acc
            for acc in accounts
            if keyword in f"{acc.get('name') or ''} {acc.get('marketingName') or ''}".lower()
        ]
        if len(matches) == 1:
            return matches[0]

    # Fallback: escolhe a conta com maior saldo absoluto (evita cartões zerados inativos).
    return max(accounts, key=lambda acc: abs(amount_to_cents(acc.get("balance")) or 0))


def compute_next_bill_month(bills: list[dict[str, Any]], override_month: str | None) -> tuple[str, str]:
    """Determina o mês alvo (`YYYY-MM`) da próxima fatura a partir da última fatura fechada.

    Args:
        bills: Lista de faturas retornadas por `/bills`.
        override_month: Mês explícito (`YYYY-MM`) informado via CLI, se houver.

    Returns:
        Tupla `(last_closed_due_date, target_month)`.
    """
    sorted_bills = sorted(
        bills,
        key=lambda item: str(item.get("dueDate") or ""),
        reverse=True,
    )
    last_due = format_iso_date(sorted_bills[0].get("dueDate")) if sorted_bills else "-"

    if override_month:
        return last_due, override_month

    if last_due != "-" and len(last_due) >= 7:
        year = int(last_due[:4])
        month = int(last_due[5:7])
        if month == 12:
            return last_due, f"{year + 1:04d}-01"
        return last_due, f"{year:04d}-{month + 1:02d}"

    now = datetime.now()
    return last_due, f"{now.year:04d}-{now.month:02d}"


def is_bill_payment_transaction(tx: dict[str, Any]) -> bool:
    """Identifica lançamentos de pagamento de fatura que não devem entrar nos gastos.

    Args:
        tx: Dicionário bruto da transação retornada pela Pluggy.

    Returns:
        `True` quando o lançamento representa pagamento/baixa de fatura.
    """
    desc = str(tx.get("description") or "").strip().lower()
    if any(pattern in desc for pattern in PAYMENT_DESCRIPTION_PATTERNS):
        return True

    category = str(tx.get("category") or "").strip().lower()
    cents = amount_to_cents(tx.get("amount")) or 0
    if cents < 0 and category in ("credit card payment", "transfers"):
        return True

    return False


def is_phantom_transaction(tx: dict[str, Any]) -> bool:
    """Identifica registros fantasmas/corrompidos do conector (ex.: `billForecastDate=0001-01`).

    Args:
        tx: Dicionário bruto da transação retornada pela Pluggy.

    Returns:
        `True` se o registro for considerado fantasma e deve ser descartado.
    """
    metadata = extract_credit_card_metadata(tx)
    forecast = str(metadata.get("billForecastDate") or "").strip()
    if forecast.startswith("0001"):
        return True
    return False


def normalize_merchant_key(description: str) -> str:
    """Normaliza a descrição de um estabelecimento removendo sufixos de parcela (`02/04`).

    Args:
        description: Descrição original da transação.

    Returns:
        Chave normalizada em minúsculas para comparar parcelas entre faturas.
    """
    cleaned = INSTALLMENT_SUFFIX_PATTERN.sub("", description.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def map_to_project_category(description: str, pluggy_category: str | None) -> str:
    """Mapeia uma transação da Pluggy para uma das 17 categorias fixas do projeto.

    Args:
        description: Descrição do estabelecimento retornada pela Pluggy.
        pluggy_category: Categoria em inglês retornada pela Pluggy (ou `None`).

    Returns:
        Nome de uma das 17 categorias válidas de `FALLBACK_LIMITS_CENTS`.
    """
    desc_lower = description.strip().lower()
    for keyword, target_cat in DESCRIPTION_CATEGORY_RULES:
        if keyword in desc_lower:
            return target_cat

    raw_cat = str(pluggy_category or "").strip().lower()
    if raw_cat in PLUGGY_CATEGORY_MAP:
        return PLUGGY_CATEGORY_MAP[raw_cat]

    return "outros"


def extract_forecast_month(tx: dict[str, Any]) -> str | None:
    """Extrai o mês `YYYY-MM` de `creditCardMetadata.billForecastDate` quando válido.

    Args:
        tx: Dicionário bruto da transação.

    Returns:
        String `YYYY-MM` ou `None` se ausente/inválido.
    """
    metadata = extract_credit_card_metadata(tx)
    raw = str(metadata.get("billForecastDate") or "").strip()
    if len(raw) >= 7 and raw[:4].isdigit() and raw[4] == "-" and raw[5:7].isdigit():
        return raw[:7]
    return None


def build_card_next_invoice(
    *,
    card: CardEnvConfig,
    account: dict[str, Any],
    bills: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    override_month: str | None = None,
    include_projected: bool = True,
) -> CardNextInvoiceResult:
    """Monta a próxima fatura consolidada de um cartão aplicando regras de PENDING e parcelas.

    Args:
        card: Configuração do cartão (Santander AA ou Itaú Azul).
        account: Conta de crédito selecionada na Pluggy.
        bills: Faturas retornadas por `/bills`.
        transactions: Todas as transações retornadas por `/v2/transactions`.
        override_month: Mês alvo opcional (`YYYY-MM`).
        include_projected: Se `True`, projeta parcelas da última fatura fechada ainda não
            lançadas em `PENDING` (necessário no Santander AA).

    Returns:
        Objeto `CardNextInvoiceResult` com lançamentos normalizados e métricas de filtro.
    """
    last_due, target_month = compute_next_bill_month(bills, override_month)
    sorted_bills = sorted(bills, key=lambda b: str(b.get("dueDate") or ""), reverse=True)
    last_bill_id = str(sorted_bills[0].get("id")) if sorted_bills and sorted_bills[0].get("id") else None

    items: list[NormalizedInvoiceItem] = []
    seen_pending_installments: set[tuple[str, int, int]] = set()
    future_skipped = 0
    phantom_skipped = 0
    payment_skipped = 0

    for tx in transactions:
        metadata = extract_credit_card_metadata(tx)
        if metadata.get("billId"):
            continue  # Pertence a uma fatura já fechada em /bills

        if is_phantom_transaction(tx):
            phantom_skipped += 1
            continue

        if is_bill_payment_transaction(tx):
            payment_skipped += 1
            continue

        forecast_month = extract_forecast_month(tx)
        if forecast_month and forecast_month > target_month:
            future_skipped += 1
            continue

        cents = amount_to_cents(tx.get("amount"))
        if cents is None or cents == 0:
            continue

        description = str(tx.get("description") or "(sem descrição)").strip()
        pluggy_cat = str(tx.get("category") or "(sem categoria)").strip()
        project_cat = map_to_project_category(description, pluggy_cat)
        inst_num = metadata.get("installmentNumber")
        total_inst = metadata.get("totalInstallments")

        if isinstance(inst_num, int) and isinstance(total_inst, int):
            seen_pending_installments.add((normalize_merchant_key(description), inst_num, total_inst))

        items.append(
            NormalizedInvoiceItem(
                card_label=card.label,
                date=format_iso_date(tx.get("date")),
                description=description,
                amount_cents=cents,
                project_category=project_cat,
                pluggy_category=pluggy_cat,
                installment_number=inst_num if isinstance(inst_num, int) else None,
                total_installments=total_inst if isinstance(total_inst, int) else None,
                projected=False,
            )
        )

    # Projeção de parcelas da última fatura fechada que continuam na próxima fatura
    # e ainda não apareceram em PENDING (comportamento observado no Santander AA).
    if include_projected and last_bill_id:
        for tx in transactions:
            metadata = extract_credit_card_metadata(tx)
            if str(metadata.get("billId") or "") != last_bill_id:
                continue
            inst_num = metadata.get("installmentNumber")
            total_inst = metadata.get("totalInstallments")
            if not (isinstance(inst_num, int) and isinstance(total_inst, int) and inst_num < total_inst):
                continue

            cents = amount_to_cents(tx.get("amount"))
            if cents is None or cents <= 0:
                continue

            description = str(tx.get("description") or "(sem descrição)").strip()
            next_num = inst_num + 1
            key = (normalize_merchant_key(description), next_num, total_inst)
            if key in seen_pending_installments:
                continue

            pluggy_cat = str(tx.get("category") or "(sem categoria)").strip()
            project_cat = map_to_project_category(description, pluggy_cat)
            items.append(
                NormalizedInvoiceItem(
                    card_label=card.label,
                    date=f"{target_month}-10",
                    description=description,
                    amount_cents=cents,
                    project_category=project_cat,
                    pluggy_category=pluggy_cat,
                    installment_number=next_num,
                    total_installments=total_inst,
                    projected=True,
                )
            )

    posted_cents = sum(item.amount_cents for item in items if not item.projected)
    projected_cents = sum(item.amount_cents for item in items if item.projected)

    return CardNextInvoiceResult(
        card_label=card.label,
        account_id=str(account.get("id") or ""),
        account_name=str(account.get("name") or account.get("marketingName") or "-").strip(),
        last_closed_due_date=last_due,
        target_month=target_month,
        items=items,
        posted_cents=posted_cents,
        projected_cents=projected_cents,
        future_skipped_count=future_skipped,
        phantom_skipped_count=phantom_skipped,
        payment_skipped_count=payment_skipped,
    )


def format_next_invoice_report(
    results: list[CardNextInvoiceResult],
    *,
    show_details: bool = False,
    show_raw_categories: bool = False,
) -> str:
    """Formata o relatório consolidado da próxima fatura agrupado por categoria.

    Args:
        results: Lista de resultados por cartão.
        show_details: Quando `True`, lista todas as transações dentro de cada categoria.
        show_raw_categories: Quando `True`, inclui também o resumo pelas categorias brutas da Pluggy.

    Returns:
        Relatório pronto para impressão no terminal.
    """
    lines: list[str] = []
    all_items = [item for res in results for item in res.items]
    target_months = sorted({res.target_month for res in results})
    month_label = ", ".join(target_months)

    lines.append("=" * 94)
    lines.append(f"PRÓXIMA FATURA CONSOLIDADA POR CATEGORIA — REFERÊNCIA {month_label}")
    lines.append("=" * 94)

    lines.append("")
    lines.append("[1] RESUMO POR CARTÃO")
    lines.append("-" * 94)
    grand_posted = 0
    grand_projected = 0
    for res in results:
        card_total = res.posted_cents + res.projected_cents
        grand_posted += res.posted_cents
        grand_projected += res.projected_cents
        notes: list[str] = []
        if res.projected_cents:
            proj_count = sum(1 for i in res.items if i.projected)
            notes.append(f"{proj_count} parcela(s) projetada(s)")
        if res.future_skipped_count:
            notes.append(f"{res.future_skipped_count} parcela(s) de meses futuros ignorada(s)")
        if res.phantom_skipped_count:
            notes.append(f"{res.phantom_skipped_count} fantasma(s) 0001-01 ignorado(s)")
        notes_str = f" | notas: {', '.join(notes)}" if notes else ""
        lines.append(
            f"  - {res.card_label:<13} ({res.account_name}): "
            f"postado={format_cents(res.posted_cents)} + "
            f"projetado={format_cents(res.projected_cents)} = "
            f"{format_cents(card_total)} ({len(res.items)} txs){notes_str}"
        )

    grand_total = grand_posted + grand_projected
    total_limit = sum(FALLBACK_LIMITS_CENTS.values())
    grand_remaining = total_limit - grand_total
    lines.append(
        f"  => TOTAL GERAL   : postado={format_cents(grand_posted)} + "
        f"projetado={format_cents(grand_projected)} = {format_cents(grand_total)} "
        f"({len(all_items)} txs)"
    )

    # 2. Tabela consolidada pelas 17 categorias do projeto
    by_cat: dict[str, list[NormalizedInvoiceItem]] = defaultdict(list)
    for item in all_items:
        by_cat[item.project_category].append(item)

    lines.append("")
    lines.append("[2] PRÓXIMA FATURA POR CATEGORIA (17 CATEGORIAS DO PROJETO)")
    lines.append("-" * 94)
    lines.append(
        f"{'Categoria':<24} | {'Gasto':>13} | {'Limite':>13} | {'Restante':>14} | {'% Uso':>6} | {'Txs':>4}"
    )
    lines.append("-" * 94)

    all_cats = sorted(
        set(FALLBACK_LIMITS_CENTS.keys()) | set(by_cat.keys()),
        key=lambda c: sum(i.amount_cents for i in by_cat.get(c, [])),
        reverse=True,
    )

    for cat in all_cats:
        cat_items = by_cat.get(cat, [])
        spent = sum(i.amount_cents for i in cat_items)
        limit = FALLBACK_LIMITS_CENTS.get(cat, 0)
        if spent == 0 and limit == 0:
            continue
        remaining = limit - spent
        pct_str = f"{(spent * 100) / limit:5.1f}%" if limit > 0 else ("  n/a" if spent == 0 else "  >∞%")
        lines.append(
            f"{cat:<24} | {format_cents(spent):>13} | {format_cents(limit):>13} | "
            f"{format_cents(remaining, show_sign=True):>14} | {pct_str:>6} | {len(cat_items):>4}"
        )

    lines.append("-" * 94)
    grand_pct = f"{(grand_total * 100) / total_limit:5.1f}%" if total_limit > 0 else "  n/a"
    lines.append(
        f"{'TOTAL':<24} | {format_cents(grand_total):>13} | {format_cents(total_limit):>13} | "
        f"{format_cents(grand_remaining, show_sign=True):>14} | {grand_pct:>6} | {len(all_items):>4}"
    )

    # 3. Breakdown opcional por categoria original da Pluggy
    if show_raw_categories:
        by_raw: dict[str, list[NormalizedInvoiceItem]] = defaultdict(list)
        for item in all_items:
            by_raw[item.pluggy_category].append(item)
        lines.append("")
        lines.append("[3] AGRUPAMENTO POR CATEGORIA ORIGINAL DA PLUGGY")
        lines.append("-" * 94)
        for raw_cat, raw_items in sorted(
            by_raw.items(),
            key=lambda kv: sum(i.amount_cents for i in kv[1]),
            reverse=True,
        ):
            raw_sum = sum(i.amount_cents for i in raw_items)
            lines.append(f"  - {raw_cat:<36} | {format_cents(raw_sum):>13} | {len(raw_items):>3} txs")

    # 4. Detalhamento opcional por transação dentro de cada categoria
    if show_details:
        lines.append("")
        lines.append("[4] LANÇAMENTOS DETALHADOS POR CATEGORIA")
        lines.append("-" * 94)
        for cat in all_cats:
            cat_items = by_cat.get(cat, [])
            if not cat_items:
                continue
            cat_total = sum(i.amount_cents for i in cat_items)
            lines.append(f"\n▸ {cat} ({len(cat_items)} txs | {format_cents(cat_total)})")
            for item in sorted(cat_items, key=lambda i: i.amount_cents, reverse=True):
                parc = (
                    f" [{item.installment_number}/{item.total_installments}]"
                    if item.installment_number and item.total_installments
                    else ""
                )
                proj = " [PROJETADA]" if item.projected else ""
                lines.append(
                    f"  - {item.date} | {item.card_label:<12} | {format_cents(item.amount_cents, show_sign=True):>14} | "
                    f"{item.description}{parc}{proj} (pluggy: {item.pluggy_category})"
                )

    lines.append("")
    lines.append("=" * 94)
    return "\n".join(lines)


def build_argument_parser() -> argparse.ArgumentParser:
    """Constrói o parser de argumentos da CLI da próxima fatura consolidada.

    Args:
        Nenhum.

    Returns:
        Instância de `argparse.ArgumentParser`.
    """
    parser = argparse.ArgumentParser(
        prog="pluggy_proxima_fatura.py",
        description=(
            "Consulta os cartões Santander AA e Itaú Azul no Meu Pluggy e organiza "
            "a próxima fatura consolidada por categoria."
        ),
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Caminho do arquivo .env com variáveis PLUGGY_* (padrão: .env).",
    )
    parser.add_argument(
        "--month",
        type=str,
        default=None,
        help="Mês alvo da fatura no formato YYYY-MM (padrão: mês seguinte à última fatura fechada).",
    )
    parser.add_argument(
        "--only",
        choices=("santander", "itau"),
        default=None,
        help="Consultar apenas um dos cartões (opcional).",
    )
    parser.add_argument(
        "--no-projected",
        action="store_true",
        help="Não projetar parcelas recorrentes da última fatura fechada ainda não postadas.",
    )
    parser.add_argument(
        "--detalhes",
        action="store_true",
        help="Listar cada transação individual dentro de cada categoria.",
    )
    parser.add_argument(
        "--raw-categories",
        action="store_true",
        help="Exibir também o agrupamento pelas categorias originais em inglês da Pluggy.",
    )
    return parser


def run_next_invoice_summary(
    *,
    env_file: Path,
    override_month: str | None = None,
    only: str | None = None,
    include_projected: bool = True,
    show_details: bool = False,
    show_raw_categories: bool = False,
    http_client: httpx.Client | None = None,
    environ: dict[str, str] | None = None,
) -> tuple[str, list[CardNextInvoiceResult]]:
    """Executa as consultas na API Pluggy para os cartões configurados e gera o relatório.

    Args:
        env_file: Caminho do `.env` local.
        override_month: Mês alvo opcional (`YYYY-MM`).
        only: Restrição opcional a `santander` ou `itau`.
        include_projected: Se `True`, projeta parcelas pendentes da última fatura fechada.
        show_details: Se `True`, inclui lançamentos individuais por categoria.
        show_raw_categories: Se `True`, inclui tabela de categorias brutas da Pluggy.
        http_client: Cliente `httpx.Client` opcional para testes com mock.
        environ: Variáveis de ambiente opcionais para testes.

    Returns:
        Tupla `(report_text, card_results)`.
    """
    client_id, client_secret, base_url, cards = load_multi_card_config(
        env_file=env_file,
        only=only,
        environ=environ,
    )

    results: list[CardNextInvoiceResult] = []
    # Autentica uma única vez e reutiliza o apiKey para ambos os itens.
    first_config = PluggyConfig(
        client_id=client_id,
        client_secret=client_secret,
        item_id=cards[0].item_id,
        base_url=base_url,
    )
    with PluggyApiClient(config=first_config, http_client=http_client) as api:
        api.authenticate()
        for card in cards:
            api._config = PluggyConfig(  # noqa: SLF001
                client_id=client_id,
                client_secret=client_secret,
                item_id=card.item_id,
                base_url=base_url,
            )
            accounts = api.fetch_credit_accounts()
            selected = select_card_account(accounts, card)
            account_id = str(selected.get("id") or "")
            bills = api.fetch_bills(account_id)
            transactions = api.fetch_transactions(account_id, date_from="")
            results.append(
                build_card_next_invoice(
                    card=card,
                    account=selected,
                    bills=bills,
                    transactions=transactions,
                    override_month=override_month,
                    include_projected=include_projected,
                )
            )

    report = format_next_invoice_report(
        results,
        show_details=show_details,
        show_raw_categories=show_raw_categories,
    )
    return report, results


def main(
    argv: list[str] | None = None,
    *,
    http_client: httpx.Client | None = None,
    environ: dict[str, str] | None = None,
) -> int:
    """Ponto de entrada da CLI `pluggy_proxima_fatura.py`.

    Args:
        argv: Argumentos opcionais da linha de comando.
        http_client: Cliente `httpx.Client` opcional para testes.
        environ: Dicionário opcional de variáveis de ambiente.

    Returns:
        Código de saída (`0` em sucesso, `1` em erro operacional).
    """
    parser = build_argument_parser()
    args = parser.parse_args(argv)

    if args.month and not re.fullmatch(r"\d{4}-\d{2}", args.month):
        print("Erro: --month deve estar no formato YYYY-MM (ex.: 2026-12).", file=sys.stderr)
        return 1

    try:
        report, _ = run_next_invoice_summary(
            env_file=args.env_file,
            override_month=args.month,
            only=args.only,
            include_projected=not args.no_projected,
            show_details=args.detalhes,
            show_raw_categories=args.raw_categories,
            http_client=http_client,
            environ=environ,
        )
    except PluggySpikeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
