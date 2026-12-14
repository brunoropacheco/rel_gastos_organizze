from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Literal, Optional

from sqlmodel import Session, select

from src.app.core.config import settings
from src.app.models.transaction import Transaction
from src.app.services.pluggy_categories import (
    BRT,
    CARD_KEY_ITAU,
    CARD_KEY_SANTANDER,
    CARD_LABELS,
    PLUGGY_SOURCES,
    REVIEW_STATUS_CONFIRMED,
    REVIEW_STATUS_IGNORED,
    REVIEW_STATUS_PENDING,
    map_pluggy_category,
)
from src.app.services.pluggy_client import (
    PluggyClient,
    PluggyItemHealth,
    PluggySyncError,
    amount_to_cents,
    evaluate_item_health,
    extract_url_password,
    redact_secrets,
    select_credit_account,
)

logger = logging.getLogger(__name__)

PAYMENT_DESCRIPTION_PATTERNS: tuple[str, ...] = (
    "pagamento de fatura",
    "pagamento com saldo",
    "deb._autom._de_fatura",
    "deb autom de fatura",
)
PAYMENT_PLUGGY_CATEGORIES: frozenset[str] = frozenset({"credit card payment", "transfers"})
INSTALLMENT_SUFFIX_PATTERN = re.compile(r"\s*\d{1,2}\s*/\s*\d{1,2}\s*$")
MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")


@dataclass(frozen=True)
class CardSyncSpec:
    """Especificação de configuração para sincronização de um cartão no Meu Pluggy."""

    card_key: str
    card_label: str
    item_id: str
    account_id_override: Optional[str]
    preferred_keywords: tuple[str, ...]
    enable_projection: bool


@dataclass
class PluggySyncSummary:
    """Resumo estruturado de uma varredura de sincronização do Meu Pluggy."""

    status: Literal["ok", "partial", "error"] = "ok"
    cards_processed: int = 0
    cards_failed: list[str] = field(default_factory=list)
    inserted_pending: int = 0
    projected_confirmed: int = 0
    projected_pending: int = 0
    reconciled: int = 0
    skipped_payments: int = 0
    skipped_phantoms: int = 0
    skipped_historical: int = 0
    projected_early: int = 0
    invoice_date_corrected: int = 0
    item_health: list[PluggyItemHealth] = field(default_factory=list)

    def to_log_line(self, telegram_status: Optional[str] = None) -> str:
        """
        Formata a linha de telemetria estruturada `pluggy_sync_summary` sem expor
        valores monetários individuais nem credenciais.

        Args:
            telegram_status: Status opcional do envio Telegram (`"ok"` ou `"error"`)
                acoplado no fechamento do ciclo agendado.

        Returns:
            String chave=valor pronta para registro em log.
        """
        base = (
            f"pluggy_sync_summary status={self.status} cards={self.cards_processed} "
            f"inserted_pending={self.inserted_pending} "
            f"projected_confirmed={self.projected_confirmed} "
            f"projected_pending={self.projected_pending} "
            f"reconciled={self.reconciled} "
            f"skipped_payments={self.skipped_payments} "
            f"skipped_phantoms={self.skipped_phantoms} "
            f"skipped_historical={self.skipped_historical} "
            f"projected_early={self.projected_early} "
            f"invoice_date_corrected={self.invoice_date_corrected}"
        )
        if telegram_status is not None:
            return f"{base} telegram={telegram_status}"
        return base


def extract_credit_card_metadata(tx: dict[str, Any]) -> dict[str, Any]:
    """
    Extrai com segurança o objeto `creditCardMetadata` de uma transação Pluggy.

    Args:
        tx: Dicionário bruto da transação retornado por `/v2/transactions`.

    Returns:
        Dicionário de metadados de cartão (vazio quando ausente).
    """
    metadata = tx.get("creditCardMetadata")
    return metadata if isinstance(metadata, dict) else {}


def extract_month(raw_date: Any) -> Optional[str]:
    """
    Extrai o prefixo `YYYY-MM` de uma string ISO-8601 quando válido e com ano > 0001.

    Args:
        raw_date: Data em string ISO-8601 ou `None`.

    Returns:
        String `YYYY-MM` válida ou `None`.
    """
    if not isinstance(raw_date, str):
        return None
    cleaned = raw_date.strip()
    if len(cleaned) < 7:
        return None
    month_part = cleaned[:7]
    if not MONTH_PATTERN.match(month_part):
        return None
    year = int(month_part[:4])
    month = int(month_part[5:7])
    if year <= 1 or not (1 <= month <= 12):
        return None
    return month_part


def add_one_month(month_str: str) -> str:
    """
    Avança uma competência `YYYY-MM` em exatamente um mês.

    Args:
        month_str: Competência no formato `YYYY-MM`.

    Returns:
        Competência do mês seguinte no formato `YYYY-MM`.
    """
    year = int(month_str[:4])
    month = int(month_str[5:7])
    if month == 12:
        return f"{year + 1:04d}-01"
    return f"{year:04d}-{month + 1:02d}"


def subtract_one_month(month_str: str) -> str:
    """
    Retrocede uma competência `YYYY-MM` em exatamente um mês (tratando virada de ano).

    Args:
        month_str: Competência no formato `YYYY-MM`.

    Returns:
        Competência do mês anterior no formato `YYYY-MM` (ex.: `"2027-01"` -> `"2026-12"`).
    """
    year = int(month_str[:4])
    month = int(month_str[5:7])
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def _parse_optional_pluggy_datetime(raw_date: Any) -> Optional[datetime]:
    """
    Tenta converter uma data ISO-8601 da API Pluggy para `datetime` UTC timezone-aware,
    retornando `None` quando ausente ou inválida (sem aplicar fallback).

    Args:
        raw_date: String ISO-8601, `datetime` ou `None`.

    Returns:
        Instância `datetime` em UTC ou `None`.
    """
    if isinstance(raw_date, datetime):
        if raw_date.tzinfo is None:
            return raw_date.replace(tzinfo=timezone.utc)
        return raw_date.astimezone(timezone.utc)

    if isinstance(raw_date, str) and raw_date.strip():
        cleaned = raw_date.strip()
        if cleaned.endswith("Z"):
            cleaned = f"{cleaned[:-1]}+00:00"
        try:
            parsed = datetime.fromisoformat(cleaned)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            return None
    return None


def compute_santander_pending_invoice_month(
    tx_date: datetime,
    card_open_month: str,
) -> str:
    """
    Calcula a competência preliminar (`YYYY-MM`) para uma transação `PENDING`
    (`billId is None`) do Santander AA aplicando o corte real do dia 8 em BRT (`UTC-3`),
    respeitando o piso `card_open_month` para jamais alocar em fatura já fechada.

    Args:
        tx_date: Data/hora da transação (timezone-aware UTC ou naive interpretada como UTC).
        card_open_month: Competência aberta do cartão derivada de `/bills` (`YYYY-MM`).

    Returns:
        Competência preliminar `YYYY-MM` (`max(card_open_month, tx_cycle_month)`).
    """
    aware_dt = tx_date.replace(tzinfo=timezone.utc) if tx_date.tzinfo is None else tx_date
    brt_date = aware_dt.astimezone(BRT).date()
    base_month = f"{brt_date.year:04d}-{brt_date.month:02d}"
    tx_cycle_month = base_month if brt_date.day <= 8 else add_one_month(base_month)
    return max(card_open_month, tx_cycle_month)


def month_to_invoice_datetime(month_str: str) -> datetime:
    """
    Converte uma competência `YYYY-MM` para a data canônica de fatura (`YYYY-MM-10T00:00:00+00:00`).

    Args:
        month_str: Competência no formato `YYYY-MM`.

    Returns:
        Instância de `datetime` UTC timezone-aware no dia 10 do mês informado.
    """
    year = int(month_str[:4])
    month = int(month_str[5:7])
    return datetime(year, month, 10, 0, 0, 0, tzinfo=timezone.utc)


def parse_pluggy_datetime(raw_date: Any, fallback: Optional[datetime] = None) -> datetime:
    """
    Converte uma data ISO-8601 retornada pela API Pluggy para `datetime` UTC timezone-aware.

    Args:
        raw_date: String ISO-8601 (ex.: `"2026-12-03T18:20:00.000Z"` ou `"2026-12-03"`).
        fallback: Data UTC de fallback caso `raw_date` seja ausente ou inválido.

    Returns:
        Instância de `datetime` com `tzinfo=timezone.utc`.
    """
    if isinstance(raw_date, datetime):
        if raw_date.tzinfo is None:
            return raw_date.replace(tzinfo=timezone.utc)
        return raw_date.astimezone(timezone.utc)

    if isinstance(raw_date, str) and raw_date.strip():
        cleaned = raw_date.strip()
        if cleaned.endswith("Z"):
            cleaned = f"{cleaned[:-1]}+00:00"
        try:
            parsed = datetime.fromisoformat(cleaned)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            pass

    return fallback or datetime.now(timezone.utc)


def get_current_cycle_month(reference_date: Optional[date] = None) -> str:
    """
    Calcula o mês (`YYYY-MM`) do ciclo da fatura atual aplicando a regra de fechamento
    no dia 10 em horário de Brasília (`BRT = UTC-3`).

    Args:
        reference_date: Data de referência opcional (padrão: data atual em BRT).

    Returns:
        Competência do ciclo atual no formato `YYYY-MM`.
    """
    ref = reference_date or datetime.now(BRT).date()
    if ref.day <= 10:
        return f"{ref.year:04d}-{ref.month:02d}"
    return add_one_month(f"{ref.year:04d}-{ref.month:02d}")


def compute_card_open_month(
    bills: list[dict[str, Any]],
    current_cycle_month: str,
) -> tuple[Optional[str], str]:
    """
    Identifica a última fatura fechada em `/bills` e determina o mês aberto (`YYYY-MM`)
    do cartão (mês seguinte ao vencimento da última fatura fechada, com fallback para
    `current_cycle_month`).

    Args:
        bills: Lista de faturas retornadas por `GET /bills`.
        current_cycle_month: Competência atual calculada pela regra do dia 10 em BRT.

    Returns:
        Tupla `(last_bill_id, card_open_month)`.
    """
    sorted_bills = sorted(
        bills,
        key=lambda b: str(b.get("dueDate") or ""),
        reverse=True,
    )
    if not sorted_bills:
        return None, current_cycle_month

    latest = sorted_bills[0]
    last_bill_id = str(latest["id"]) if latest.get("id") is not None else None
    last_due_month = extract_month(latest.get("dueDate"))
    if last_due_month:
        return last_bill_id, add_one_month(last_due_month)
    return last_bill_id, current_cycle_month


def is_phantom_transaction(tx: dict[str, Any]) -> bool:
    """
    Identifica registros fantasmas do conector Santander (`billForecastDate`
    iniciando em `"0001"` e `billPostDate` nulo/vazio).

    Args:
        tx: Dicionário bruto da transação Pluggy.

    Returns:
        `True` quando o registro deve ser descartado como fantasma.
    """
    metadata = extract_credit_card_metadata(tx)
    forecast = str(metadata.get("billForecastDate") or "").strip()
    post_date = metadata.get("billPostDate")
    has_post_date = post_date is not None and str(post_date).strip() != ""
    return forecast.startswith("0001") and not has_post_date


def is_bill_payment_transaction(tx: dict[str, Any], amount_cents: int) -> bool:
    """
    Identifica lançamentos de pagamento/baixa de fatura nos dois bancos
    (`PAGAMENTO DE FATURA`, `PAGAMENTO COM SALDO`, débito automático de fatura
    ou créditos negativos em `Credit card payment`/`Transfers`).

    Args:
        tx: Dicionário bruto da transação Pluggy.
        amount_cents: Valor normalizado da transação em centavos assinados.

    Returns:
        `True` se a transação for pagamento de fatura e dever ser descartada.
    """
    desc = str(tx.get("description") or "").strip().lower()
    if any(pattern in desc for pattern in PAYMENT_DESCRIPTION_PATTERNS):
        return True

    category = str(tx.get("category") or "").strip().lower()
    if amount_cents < 0 and category in PAYMENT_PLUGGY_CATEGORIES:
        return True

    return False


def normalize_merchant_key(description: str) -> str:
    """
    Normaliza a descrição do estabelecimento removendo sufixos de parcela (`XX/YY`)
    e espaços extras para pareamento de parcelas entre faturas.

    Args:
        description: Descrição original da transação.

    Returns:
        Chave normalizada em minúsculas.
    """
    cleaned = INSTALLMENT_SUFFIX_PATTERN.sub("", (description or "").strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_optional_int(value: Any) -> Optional[int]:
    """
    Extrai um inteiro válido ignorando booleanos e valores nulos.

    Args:
        value: Valor bruto vindo dos metadados da API.

    Returns:
        Inteiro válido ou `None`.
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    return None


def _same_invoice_month(dt_a: Optional[datetime], dt_b: datetime) -> bool:
    """
    Verifica se duas datas de fatura pertencem ao mesmo ano e mês, independente de timezone.

    Args:
        dt_a: Primeira data (pode ser `None` ou naive em SQLite).
        dt_b: Segunda data de referência.

    Returns:
        `True` quando ambas existem e compartilham `(year, month)`.
    """
    if dt_a is None:
        return False
    return dt_a.year == dt_b.year and dt_a.month == dt_b.month


def _amounts_compatible(amount_a: int, amount_b: int) -> bool:
    """
    Avalia se dois valores de parcela são compatíveis considerando pequenas diferenças
    de centavos por arredondamento entre parcelas consecutivas.

    Args:
        amount_a: Primeiro valor em centavos.
        amount_b: Segundo valor em centavos.

    Returns:
        `True` se a diferença absoluta ficar dentro da tolerância (R$ 1,00 ou 5%).
    """
    tolerance = max(100, int(abs(amount_b) * 0.05))
    return abs(amount_a - amount_b) <= tolerance


def _find_matching_projection(
    session: Session,
    *,
    card_key: str,
    installment: int,
    total_installments: int,
    invoice_date: datetime,
    merchant_key: str,
    amount_cents: int,
) -> Optional[Transaction]:
    """
    Busca uma projeção ativa correspondente no banco para promoção in-place quando
    a parcela real do Santander AA chega no fechamento da fatura.

    Args:
        session: Sessão síncrona do SQLModel.
        card_key: Chave do cartão (`santander_aa`).
        installment: Número da parcela real recém-chegada.
        total_installments: Total de parcelas da compra.
        invoice_date: Data de fatura da parcela real.
        merchant_key: Estabelecimento normalizado sem sufixo `XX/YY`.
        amount_cents: Valor em centavos da parcela real (usado para desempate).

    Returns:
        Registro `Transaction` projetado mais compatível ou `None`.
    """
    stmt = select(Transaction).where(
        Transaction.is_projected == True,  # noqa: E712
        Transaction.card_key == card_key,
        Transaction.installment == installment,
        Transaction.total_installments == total_installments,
    )
    candidates = [
        proj
        for proj in session.exec(stmt).all()
        if _same_invoice_month(proj.invoice_date, invoice_date)
        and normalize_merchant_key(proj.description) == merchant_key
    ]
    if not candidates:
        return None
    return min(candidates, key=lambda p: (abs(p.amount_cents - amount_cents), p.id or 0))


def _find_previous_confirmed_installment(
    session: Session,
    *,
    prev_tx_id: Optional[str],
    card_key: str,
    prev_installment: int,
    total_installments: int,
    merchant_key: str,
    amount_cents: int,
    prev_invoice_month: Optional[str] = None,
) -> Optional[Transaction]:
    """
    Busca no banco a parcela anterior confirmada correspondente para herança de
    categoria e status na projeção da parcela seguinte do Santander AA, suportando
    tanto lookup exato por `external_id` quanto fallback sem restrição de
    `external_id IS NULL` (cobrindo trocas de ID entre `PENDING` e `POSTED`).

    Args:
        session: Sessão síncrona do SQLModel.
        prev_tx_id: UUID Pluggy opcional da parcela anterior na última fatura fechada.
        card_key: Chave do cartão (`santander_aa`).
        prev_installment: Número da parcela anterior (`N`).
        total_installments: Total de parcelas (`T`).
        merchant_key: Estabelecimento normalizado.
        amount_cents: Valor em centavos da parcela anterior para desempate.
        prev_invoice_month: Competência `YYYY-MM` preferencial da parcela anterior.

    Returns:
        Registro `Transaction` confirmado encontrado ou `None`.
    """
    if prev_tx_id:
        by_ext = session.exec(
            select(Transaction).where(Transaction.external_id == prev_tx_id)
        ).first()
        if by_ext is not None:
            return by_ext if by_ext.review_status == REVIEW_STATUS_CONFIRMED else None

    stmt = select(Transaction).where(
        Transaction.card_key == card_key,
        Transaction.source.in_(PLUGGY_SOURCES),
        Transaction.installment == prev_installment,
        Transaction.total_installments == total_installments,
        Transaction.review_status == REVIEW_STATUS_CONFIRMED,
    )
    candidates = [
        tx
        for tx in session.exec(stmt).all()
        if normalize_merchant_key(tx.description) == merchant_key
        and _amounts_compatible(tx.amount_cents, amount_cents)
    ]
    if not candidates:
        return None

    prev_month_dt = month_to_invoice_datetime(prev_invoice_month) if prev_invoice_month else None
    return min(
        candidates,
        key=lambda t: (
            0 if (prev_month_dt is not None and _same_invoice_month(t.invoice_date, prev_month_dt)) else 1,
            abs(t.amount_cents - amount_cents),
            -(t.id or 0),
        ),
    )


def _load_target_month_installments(
    session: Session,
    *,
    card_key: str,
    target_invoice_date: datetime,
) -> tuple[list[Transaction], list[Transaction]]:
    """
    Carrega as parcelas reais e as parcelas projetadas já existentes no mês-alvo
    para suportar deduplicação forte em 3 camadas com pareamento 1-para-1.

    Args:
        session: Sessão síncrona do SQLModel.
        card_key: Chave do cartão (`santander_aa`).
        target_invoice_date: Data canônica da fatura-alvo.

    Returns:
        Tupla `(real_target_installments, projected_target_installments)`.
    """
    rows = [
        tx
        for tx in session.exec(
            select(Transaction).where(
                Transaction.card_key == card_key,
                Transaction.source.in_(PLUGGY_SOURCES),
                Transaction.installment.is_not(None),
                Transaction.total_installments.is_not(None),
            )
        ).all()
        if _same_invoice_month(tx.invoice_date, target_invoice_date)
    ]
    reals = [tx for tx in rows if not tx.is_projected]
    projected = [tx for tx in rows if tx.is_projected]
    return reals, projected


def _project_installment_if_missing(
    session: Session,
    *,
    card_key: str,
    target_month: str,
    target_invoice_date: datetime,
    projection_key: str,
    description: str,
    merchant_key: str,
    next_inst: int,
    total_inst: int,
    cents: int,
    pluggy_category: Optional[str],
    inherited_category: Optional[str],
    inherited_suggested: Optional[str],
    inherited_reviewed_at: Optional[datetime],
    is_confirmed_inheritance: bool,
    real_target_installments: list[Transaction],
    projected_target_installments: list[Transaction],
    paired_real_ids: set[int],
    paired_projected_ids: set[int],
    counters: dict[str, int],
    is_early: bool = False,
) -> bool:
    """
    Insere uma parcela projetada `N+1/T` em `target_month` apenas quando passa pelas
    3 camadas de deduplicação: (1) `projection_key` exata, (2) parcela real 1-para-1
    no mês-alvo e (3) projeção existente 1-para-1 no mês-alvo.

    Args:
        session: Sessão síncrona do SQLModel.
        card_key: Chave do cartão (`santander_aa`).
        target_month: Competência alvo (`YYYY-MM`).
        target_invoice_date: Data canônica da fatura alvo.
        projection_key: Chave única determinística da projeção.
        description: Descrição da transação original.
        merchant_key: Estabelecimento normalizado sem sufixo `XX/YY`.
        next_inst: Número da parcela projetada (`N+1`).
        total_inst: Total de parcelas (`T`).
        cents: Valor em centavos positivos da parcela.
        pluggy_category: Categoria bruta Pluggy da parcela fonte.
        inherited_category: Categoria herdada quando a anterior está confirmada.
        inherited_suggested: Sugestão original herdada ou `None`.
        inherited_reviewed_at: Timestamp de revisão herdado ou `None`.
        is_confirmed_inheritance: `True` quando nasce `confirmada`; `False` para `pendente`.
        real_target_installments: Parcelas reais existentes em `target_month`.
        projected_target_installments: Parcelas projetadas existentes em `target_month`.
        paired_real_ids: IDs de parcelas reais já pareadas nesta execução.
        paired_projected_ids: IDs de projeções já pareadas nesta execução.
        counters: Dicionário mutável de contadores do cartão.
        is_early: Indica se a projeção veio da etapa antecipada (Etapa 2B).

    Returns:
        `True` se uma nova projeção foi inserida; `False` se já estava coberta.
    """
    # Camada 1: idempotência por projection_key exata.
    existing_proj = session.exec(
        select(Transaction).where(Transaction.projection_key == projection_key)
    ).first()
    if existing_proj is not None:
        if existing_proj.id is not None:
            paired_projected_ids.add(existing_proj.id)
        return False

    # Camada 2: parcela real correspondente já presente no mês-alvo (1-para-1).
    matching_reals = [
        tx
        for tx in real_target_installments
        if (tx.id not in paired_real_ids)
        and tx.installment == next_inst
        and tx.total_installments == total_inst
        and normalize_merchant_key(tx.description) == merchant_key
        and _amounts_compatible(tx.amount_cents, cents)
    ]
    if matching_reals:
        best_real = min(matching_reals, key=lambda t: (abs(t.amount_cents - cents), t.id or 0))
        if best_real.id is not None:
            paired_real_ids.add(best_real.id)
        return False

    # Camada 3: projeção já existente no mês-alvo (ex.: projeção antecipada vs. /bills).
    matching_projected = [
        tx
        for tx in projected_target_installments
        if (tx.id not in paired_projected_ids)
        and tx.installment == next_inst
        and tx.total_installments == total_inst
        and normalize_merchant_key(tx.description) == merchant_key
        and _amounts_compatible(tx.amount_cents, cents)
    ]
    if matching_projected:
        best_proj = min(matching_projected, key=lambda t: (abs(t.amount_cents - cents), t.id or 0))
        if best_proj.id is not None:
            paired_projected_ids.add(best_proj.id)
        return False

    if is_confirmed_inheritance and inherited_category:
        review_status = REVIEW_STATUS_CONFIRMED
        category_name = inherited_category
        suggested_category = inherited_suggested or inherited_category
        reviewed_at = inherited_reviewed_at or datetime.now(timezone.utc)
        counters["projected_confirmed"] += 1
    else:
        suggested = inherited_suggested or map_pluggy_category(pluggy_category)
        review_status = REVIEW_STATUS_PENDING
        category_name = suggested
        suggested_category = suggested
        reviewed_at = None
        counters["projected_pending"] += 1

    if is_early:
        counters["projected_early"] += 1

    proj_hash = f"proj:{hashlib.sha256(projection_key.encode('utf-8')).hexdigest()}"
    projected_tx = Transaction(
        description=description,
        amount_cents=cents,
        date=target_invoice_date,
        invoice_date=target_invoice_date,
        hash_signature=proj_hash,
        external_id=None,
        projection_key=projection_key,
        card_key=card_key,
        installment=next_inst,
        total_installments=total_inst,
        pluggy_category=pluggy_category,
        suggested_category=suggested_category,
        category_name=category_name,
        review_status=review_status,
        is_projected=True,
        source="pluggy_projected",
        reviewed_at=reviewed_at,
    )
    session.add(projected_tx)
    session.flush()
    projected_target_installments.append(projected_tx)
    if projected_tx.id is not None:
        paired_projected_ids.add(projected_tx.id)
    return True


def _sync_single_card(
    session: Session,
    *,
    spec: CardSyncSpec,
    bills: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    current_cycle_month: str,
    reference_date: Optional[date] = None,
) -> dict[str, int]:
    """
    Processa faturas e transações de um único cartão aplicando descarte, corte real
    do dia 8 BRT no Santander AA, janela de reconciliação de `prev_cycle_month` com
    anti-backfill, upsert imutável pós-revisão, promoção in-place e projeção
    resiliente (pós-`/bills` + antecipada com deduplicação em 3 camadas).

    Args:
        session: Sessão síncrona do SQLModel (commit/rollback gerenciados pelo chamador).
        spec: Especificação do cartão (`santander_aa` ou `itau_azul`).
        bills: Faturas fechadas retornadas por `GET /bills`.
        transactions: Transações retornadas por `GET /v2/transactions`.
        current_cycle_month: Competência atual (`YYYY-MM`) pela regra do dia 10 em BRT.
        reference_date: Data de referência opcional em BRT para janela dos dias 9 e 10.

    Returns:
        Dicionário com contagens operacionais do cartão.
    """
    counters = {
        "inserted_pending": 0,
        "projected_confirmed": 0,
        "projected_pending": 0,
        "reconciled": 0,
        "skipped_payments": 0,
        "skipped_phantoms": 0,
        "skipped_historical": 0,
        "projected_early": 0,
        "invoice_date_corrected": 0,
    }

    bills_by_id: dict[str, dict[str, Any]] = {
        str(bill["id"]): bill for bill in bills if bill.get("id") is not None
    }
    last_bill_id, card_open_month = compute_card_open_month(bills, current_cycle_month)
    prev_cycle_month = subtract_one_month(current_cycle_month)

    # 1. Ingestão das transações reais da fatura atual, futuras e janela prev_cycle_month
    for raw_tx in transactions:
        external_id = str(raw_tx.get("id") or "").strip()
        if not external_id:
            continue

        metadata = extract_credit_card_metadata(raw_tx)
        raw_bill_id = metadata.get("billId")
        bill_id = str(raw_bill_id) if raw_bill_id is not None and str(raw_bill_id).strip() else None
        is_prev_cycle_bill = False

        if bill_id is not None:
            bill = bills_by_id.get(bill_id)
            bill_month = extract_month(bill.get("dueDate")) if bill else extract_month(raw_tx.get("date"))
            if bill_month and bill_month < prev_cycle_month:
                counters["skipped_historical"] += 1
                continue
            if bill_month and bill_month == prev_cycle_month:
                is_prev_cycle_bill = True
            invoice_month = bill_month or card_open_month
        else:
            if is_phantom_transaction(raw_tx):
                counters["skipped_phantoms"] += 1
                continue

            if spec.card_key == CARD_KEY_ITAU:
                forecast_month = extract_month(metadata.get("billForecastDate"))
                if forecast_month and forecast_month >= card_open_month:
                    invoice_month = forecast_month
                else:
                    invoice_month = card_open_month
            else:
                # No Santander AA, PENDING aplica corte real do dia 8 em BRT
                # (respeitando piso card_open_month); data ausente cai direto em card_open_month.
                parsed_pending_dt = _parse_optional_pluggy_datetime(raw_tx.get("date"))
                if parsed_pending_dt is not None:
                    invoice_month = compute_santander_pending_invoice_month(
                        parsed_pending_dt,
                        card_open_month,
                    )
                else:
                    invoice_month = card_open_month

        if bill_id is not None and is_phantom_transaction(raw_tx):
            counters["skipped_phantoms"] += 1
            continue

        amount_cents = amount_to_cents(raw_tx.get("amount"))
        if amount_cents is None or amount_cents == 0:
            continue

        if is_bill_payment_transaction(raw_tx, amount_cents):
            counters["skipped_payments"] += 1
            continue

        invoice_date = month_to_invoice_datetime(invoice_month)
        tx_date = parse_pluggy_datetime(raw_tx.get("date"), fallback=invoice_date)
        description = str(raw_tx.get("description") or "(sem descrição)").strip()[:255]
        pluggy_category = str(raw_tx.get("category") or "").strip()[:100] or None
        installment = _parse_optional_int(metadata.get("installmentNumber"))
        total_installments = _parse_optional_int(metadata.get("totalInstallments"))

        existing_tx = session.exec(
            select(Transaction).where(Transaction.external_id == external_id)
        ).first()

        if existing_tx is not None:
            if bill_id is not None and not _same_invoice_month(existing_tx.invoice_date, invoice_date):
                counters["invoice_date_corrected"] += 1
            # Atualiza metadados sem nunca violar imutabilidade de revisão/sugestão.
            existing_tx.invoice_date = invoice_date
            existing_tx.date = tx_date
            existing_tx.amount_cents = amount_cents
            existing_tx.description = description
            existing_tx.installment = installment
            existing_tx.total_installments = total_installments
            existing_tx.pluggy_category = pluggy_category
            existing_tx.card_key = spec.card_key
            session.add(existing_tx)
            session.flush()
            counters["reconciled"] += 1
            continue

        # Promoção in-place de parcela projetada no Santander AA quando chega a parcela real.
        if (
            spec.enable_projection
            and installment is not None
            and total_installments is not None
        ):
            merchant_key = normalize_merchant_key(description)
            projected_tx = _find_matching_projection(
                session,
                card_key=spec.card_key,
                installment=installment,
                total_installments=total_installments,
                invoice_date=invoice_date,
                merchant_key=merchant_key,
                amount_cents=amount_cents,
            )
            if projected_tx is not None:
                projected_tx.external_id = external_id
                projected_tx.hash_signature = f"pluggy:{external_id}"
                projected_tx.source = "pluggy"
                projected_tx.is_projected = False
                projected_tx.projection_key = None
                projected_tx.date = tx_date
                projected_tx.invoice_date = invoice_date
                projected_tx.amount_cents = amount_cents
                projected_tx.description = description
                projected_tx.pluggy_category = pluggy_category
                # Preserva integralmente category_name, suggested_category, review_status e reviewed_at.
                session.add(projected_tx)
                session.flush()
                counters["reconciled"] += 1
                continue

        # Regra anti-backfill (E07-OQ-2): transações inéditas de prev_cycle_month não
        # são inseridas como pendentes para evitar pendências órfãs invisíveis em /revisao.
        if is_prev_cycle_bill:
            counters["skipped_historical"] += 1
            continue

        suggested = map_pluggy_category(pluggy_category)
        new_tx = Transaction(
            description=description,
            amount_cents=amount_cents,
            date=tx_date,
            invoice_date=invoice_date,
            hash_signature=f"pluggy:{external_id}",
            external_id=external_id,
            projection_key=None,
            card_key=spec.card_key,
            installment=installment,
            total_installments=total_installments,
            pluggy_category=pluggy_category,
            suggested_category=suggested,
            category_name=suggested,
            review_status=REVIEW_STATUS_PENDING,
            is_projected=False,
            source="pluggy",
        )
        session.add(new_tx)
        session.flush()
        counters["inserted_pending"] += 1

    # 2. Projeção de parcelas recorrentes N+1/T somente no Santander AA
    if spec.enable_projection:
        ref_date = reference_date or datetime.now(BRT).date()
        next_cycle_month = add_one_month(current_cycle_month)

        # Etapa 2A: projeção oficial pós-/bills para card_open_month (>= current_cycle_month)
        if last_bill_id is not None and card_open_month >= current_cycle_month:
            open_invoice_date = month_to_invoice_datetime(card_open_month)
            prev_invoice_month = subtract_one_month(card_open_month)
            real_open, projected_open = _load_target_month_installments(
                session,
                card_key=spec.card_key,
                target_invoice_date=open_invoice_date,
            )
            paired_real_ids: set[int] = set()
            paired_projected_ids: set[int] = set()

            for prev_tx in transactions:
                metadata = extract_credit_card_metadata(prev_tx)
                if str(metadata.get("billId") or "") != last_bill_id:
                    continue
                if is_phantom_transaction(prev_tx):
                    continue

                inst_num = _parse_optional_int(metadata.get("installmentNumber"))
                total_inst = _parse_optional_int(metadata.get("totalInstallments"))
                if inst_num is None or total_inst is None or not (1 <= inst_num < total_inst):
                    continue

                cents = amount_to_cents(prev_tx.get("amount"))
                if cents is None or cents <= 0:
                    continue
                if is_bill_payment_transaction(prev_tx, cents):
                    continue

                prev_tx_id = str(prev_tx.get("id") or "").strip()
                if not prev_tx_id:
                    continue

                next_inst = inst_num + 1
                description = str(prev_tx.get("description") or "(sem descrição)").strip()[:255]
                merchant_key = normalize_merchant_key(description)
                projection_key = f"{spec.card_key}|{prev_tx_id}|{next_inst}/{total_inst}|{card_open_month}"

                prev_confirmed = _find_previous_confirmed_installment(
                    session,
                    prev_tx_id=prev_tx_id,
                    card_key=spec.card_key,
                    prev_installment=inst_num,
                    total_installments=total_inst,
                    merchant_key=merchant_key,
                    amount_cents=cents,
                    prev_invoice_month=prev_invoice_month,
                )
                pluggy_category = str(prev_tx.get("category") or "").strip()[:100] or None

                _project_installment_if_missing(
                    session,
                    card_key=spec.card_key,
                    target_month=card_open_month,
                    target_invoice_date=open_invoice_date,
                    projection_key=projection_key,
                    description=description,
                    merchant_key=merchant_key,
                    next_inst=next_inst,
                    total_inst=total_inst,
                    cents=cents,
                    pluggy_category=pluggy_category,
                    inherited_category=prev_confirmed.category_name if prev_confirmed else None,
                    inherited_suggested=prev_confirmed.suggested_category if prev_confirmed else None,
                    inherited_reviewed_at=prev_confirmed.reviewed_at if prev_confirmed else None,
                    is_confirmed_inheritance=bool(prev_confirmed and prev_confirmed.category_name),
                    real_target_installments=real_open,
                    projected_target_installments=projected_open,
                    paired_real_ids=paired_real_ids,
                    paired_projected_ids=paired_projected_ids,
                    counters=counters,
                    is_early=False,
                )

        # Etapa 2B: projeção antecipada a partir do PostgreSQL (atraso /bills ou dias 9-10 BRT)
        early_targets: list[tuple[str, str]] = []
        if card_open_month < current_cycle_month:
            early_targets.append((prev_cycle_month, current_cycle_month))
        if ref_date.day in (9, 10) and card_open_month < next_cycle_month:
            early_targets.append((current_cycle_month, next_cycle_month))

        for source_month, target_month in early_targets:
            source_invoice_date = month_to_invoice_datetime(source_month)
            target_invoice_date = month_to_invoice_datetime(target_month)
            real_target, projected_target = _load_target_month_installments(
                session,
                card_key=spec.card_key,
                target_invoice_date=target_invoice_date,
            )
            paired_real_ids_early: set[int] = set()
            paired_projected_ids_early: set[int] = set()

            source_rows = [
                tx
                for tx in session.exec(
                    select(Transaction)
                    .where(
                        Transaction.card_key == spec.card_key,
                        Transaction.source.in_(PLUGGY_SOURCES),
                        Transaction.installment.is_not(None),
                        Transaction.total_installments.is_not(None),
                        Transaction.amount_cents > 0,
                        Transaction.review_status != REVIEW_STATUS_IGNORED,
                    )
                    .order_by(Transaction.id.asc())
                ).all()
                if _same_invoice_month(tx.invoice_date, source_invoice_date)
                and tx.installment is not None
                and tx.total_installments is not None
                and 1 <= tx.installment < tx.total_installments
            ]

            for source_tx in source_rows:
                next_inst = int(source_tx.installment) + 1
                total_inst = int(source_tx.total_installments)
                source_ref_id = source_tx.external_id or f"db:{source_tx.id}"
                projection_key = f"{spec.card_key}|{source_ref_id}|{next_inst}/{total_inst}|{target_month}"
                merchant_key = normalize_merchant_key(source_tx.description)
                is_confirmed = bool(
                    source_tx.review_status == REVIEW_STATUS_CONFIRMED and source_tx.category_name
                )

                _project_installment_if_missing(
                    session,
                    card_key=spec.card_key,
                    target_month=target_month,
                    target_invoice_date=target_invoice_date,
                    projection_key=projection_key,
                    description=source_tx.description,
                    merchant_key=merchant_key,
                    next_inst=next_inst,
                    total_inst=total_inst,
                    cents=source_tx.amount_cents,
                    pluggy_category=source_tx.pluggy_category,
                    inherited_category=source_tx.category_name if is_confirmed else None,
                    inherited_suggested=source_tx.suggested_category,
                    inherited_reviewed_at=source_tx.reviewed_at if is_confirmed else None,
                    is_confirmed_inheritance=is_confirmed,
                    real_target_installments=real_target,
                    projected_target_installments=projected_target,
                    paired_real_ids=paired_real_ids_early,
                    paired_projected_ids=paired_projected_ids_early,
                    counters=counters,
                    is_early=True,
                )

    return counters


def _build_card_specs() -> list[CardSyncSpec]:
    """
    Monta a lista fixa dos dois cartões monitorados (Santander AA e Itaú Azul)
    a partir das variáveis carregadas em `settings`.

    Args:
        Nenhum.

    Returns:
        Lista com as especificações de Santander AA e Itaú Azul.
    """
    return [
        CardSyncSpec(
            card_key=CARD_KEY_SANTANDER,
            card_label=CARD_LABELS[CARD_KEY_SANTANDER],
            item_id=settings.pluggy_item_id_santander,
            account_id_override=settings.pluggy_account_id_santander,
            preferred_keywords=("aadvantage", "black", "7444"),
            enable_projection=True,
        ),
        CardSyncSpec(
            card_key=CARD_KEY_ITAU,
            card_label=CARD_LABELS[CARD_KEY_ITAU],
            item_id=settings.pluggy_item_id_itau,
            account_id_override=settings.pluggy_account_id_itau,
            preferred_keywords=("azul", "infinite", "0185"),
            enable_projection=False,
        ),
    ]


def _runtime_secrets() -> tuple[str, ...]:
    """
    Reúne os segredos configurados na aplicação (incluindo `itemId`s Pluggy) para
    sanitização defensiva de logs e exceções.

    Args:
        Nenhum.

    Returns:
        Tupla de strings sensíveis que nunca devem aparecer em logs.
    """
    return (
        settings.pluggy_client_secret,
        settings.webhook_api_key,
        settings.pluggy_item_id_santander,
        settings.pluggy_item_id_itau,
        extract_url_password(settings.database_url),
    )


def _log_item_health(health: PluggyItemHealth) -> None:
    """
    Registra a telemetria estruturada segura `pluggy_item_health` sem expor `itemId`
    nem credenciais.

    Args:
        health: Snapshot de saúde avaliado de um cartão monitorado.

    Returns:
        None.
    """
    stale_str = f"{health.stale_hours:.1f}" if health.stale_hours is not None else "none"
    exec_str = health.execution_status or "none"
    logger.info(
        "pluggy_item_health card=%s status=%s execution_status=%s stale_hours=%s alert=%s",
        health.card_key,
        health.status,
        exec_str,
        stale_str,
        str(health.is_alert).lower(),
    )


async def _collect_single_card_health(
    active_client: PluggyClient,
    spec: CardSyncSpec,
    *,
    secrets: tuple[str, ...],
    now_utc: Optional[datetime] = None,
) -> Optional[PluggyItemHealth]:
    """
    Consulta `GET /items/{itemId}` de um cartão com degradação graciosa, registrando
    `pluggy_item_health` em sucesso ou warning sanitizado em falha sem interromper o fluxo.

    Args:
        active_client: Instância autenticada de `PluggyClient`.
        spec: Especificação do cartão monitorado.
        secrets: Tupla de segredos para redação defensiva.
        now_utc: Timestamp UTC de referência opcional.

    Returns:
        `PluggyItemHealth` quando obtido com sucesso, ou `None` em falha degradada.
    """
    try:
        raw_item = await active_client.fetch_item(spec.item_id)
    except Exception as exc:
        safe_msg = redact_secrets(str(exc), (*secrets, spec.item_id))
        logger.warning(
            "Falha ao consultar saúde do item Pluggy para %s: %s",
            spec.card_key,
            safe_msg,
        )
        return None

    health = evaluate_item_health(
        raw_item,
        card_key=spec.card_key,
        card_label=spec.card_label,
        now_utc=now_utc,
    )
    _log_item_health(health)
    return health


async def fetch_cards_health(
    *,
    client: Optional[PluggyClient] = None,
    now_utc: Optional[datetime] = None,
    timeout: float = 5.0,
) -> list[PluggyItemHealth]:
    """
    Consulta read-only e com degradação graciosa de `GET /items/{itemId}` para
    `Santander AA` e `Itaú Azul`, usada pelo disparo sob demanda (`POST /api/reports/telegram`).
    Em caso de falha de autenticação ou rede, registra warning sanitizado e retorna
    os itens obtidos (ou lista vazia), sem jamais impedir o envio do relatório financeiro.

    Args:
        client: Instância opcional de `PluggyClient` (útil em testes).
        now_utc: Timestamp UTC de referência opcional.
        timeout: Timeout máximo em segundos por chamada (padrão `5.0`).

    Returns:
        Lista de `PluggyItemHealth` obtidos com sucesso.
    """
    card_specs = _build_card_specs()
    secrets = _runtime_secrets()
    owns_client = client is None
    active_client = client or PluggyClient(
        client_id=settings.pluggy_client_id,
        client_secret=settings.pluggy_client_secret,
        base_url=settings.pluggy_api_base_url,
        timeout=timeout,
        max_retries=0,
        extra_secrets=secrets,
    )

    try:
        try:
            await active_client.authenticate()
        except Exception as exc:
            safe_msg = redact_secrets(str(exc), secrets)
            logger.warning("Falha ao autenticar no Pluggy para checar saúde dos cartões: %s", safe_msg)
            return []

        results = await asyncio.gather(
            *(
                _collect_single_card_health(
                    active_client,
                    spec,
                    secrets=secrets,
                    now_utc=now_utc,
                )
                for spec in card_specs
            ),
            return_exceptions=True,
        )
        health_list: list[PluggyItemHealth] = []
        for item in results:
            if isinstance(item, PluggyItemHealth):
                health_list.append(item)
        return health_list
    finally:
        if owns_client:
            await active_client.aclose()


async def run_sync_and_reconcile(
    session: Session,
    *,
    client: Optional[PluggyClient] = None,
    reference_date: Optional[date] = None,
    emit_summary_log: bool = True,
) -> PluggySyncSummary:
    """
    Sincroniza faturas e transações dos cartões Santander AA e Itaú Azul via API
    pessoal do Meu Pluggy, coleta saúde operacional de cada item (`GET /items/{id}`),
    aplica rollback isolado por cartão, sanitiza segredos e registra a telemetria
    estruturada `pluggy_sync_summary`.

    Args:
        session: Sessão síncrona ativa do SQLModel.
        client: Instância opcional de `PluggyClient` (útil para injeção em testes).
        reference_date: Data de referência opcional em BRT para cálculo do ciclo dia 10.
        emit_summary_log: Quando `True`, registra `pluggy_sync_summary` ao encerrar a
            varredura (`run_cron.py` usa `False` para emitir o log final único já com `telegram=`).

    Returns:
        Instância de `PluggySyncSummary` contendo status, contagens e `item_health`.
    """
    summary = PluggySyncSummary()
    current_cycle_month = get_current_cycle_month(reference_date)
    card_specs = _build_card_specs()
    secrets = _runtime_secrets()

    owns_client = client is None
    active_client = client or PluggyClient(
        client_id=settings.pluggy_client_id,
        client_secret=settings.pluggy_client_secret,
        base_url=settings.pluggy_api_base_url,
        extra_secrets=secrets,
    )

    try:
        try:
            await active_client.authenticate()
        except Exception as exc:
            safe_msg = redact_secrets(str(exc), secrets)
            logger.error("Falha ao autenticar na API Meu Pluggy: %s", safe_msg)
            summary.status = "error"
            summary.cards_failed = [spec.card_key for spec in card_specs]
            if emit_summary_log:
                logger.error(summary.to_log_line())
            return summary

        for spec in card_specs:
            # Coleta isolada de saúde do item (nunca interrompe o sync de contas/transações).
            health = await _collect_single_card_health(
                active_client,
                spec,
                secrets=secrets,
            )
            if health is not None:
                summary.item_health.append(health)

            try:
                accounts = await active_client.fetch_credit_accounts(spec.item_id)
                selected_account = select_credit_account(
                    accounts,
                    card_label=spec.card_label,
                    account_id_override=spec.account_id_override,
                    preferred_keywords=spec.preferred_keywords,
                )
                account_id = str(selected_account.get("id") or "").strip()
                if not account_id:
                    raise PluggySyncError(
                        f"Conta selecionada sem identificador válido para {spec.card_label}."
                    )

                bills = await active_client.fetch_bills(account_id)
                transactions = await active_client.fetch_transactions(account_id)

                card_counters = _sync_single_card(
                    session,
                    spec=spec,
                    bills=bills,
                    transactions=transactions,
                    current_cycle_month=current_cycle_month,
                    reference_date=reference_date,
                )
                session.commit()

                summary.cards_processed += 1
                summary.inserted_pending += card_counters["inserted_pending"]
                summary.projected_confirmed += card_counters["projected_confirmed"]
                summary.projected_pending += card_counters["projected_pending"]
                summary.reconciled += card_counters["reconciled"]
                summary.skipped_payments += card_counters["skipped_payments"]
                summary.skipped_phantoms += card_counters["skipped_phantoms"]
                summary.skipped_historical += card_counters["skipped_historical"]
                summary.projected_early += card_counters["projected_early"]
                summary.invoice_date_corrected += card_counters["invoice_date_corrected"]
            except Exception as exc:
                session.rollback()
                safe_msg = redact_secrets(str(exc), secrets)
                logger.error(
                    "Falha ao sincronizar cartão %s (rollback isolado aplicado): %s",
                    spec.card_key,
                    safe_msg,
                )
                summary.cards_failed.append(spec.card_key)

        if summary.cards_processed == len(card_specs):
            summary.status = "ok"
            if emit_summary_log:
                logger.info(summary.to_log_line())
        elif summary.cards_processed > 0:
            summary.status = "partial"
            if emit_summary_log:
                logger.error(summary.to_log_line())
        else:
            summary.status = "error"
            if emit_summary_log:
                logger.error(summary.to_log_line())

        return summary
    finally:
        if owns_client:
            await active_client.aclose()
