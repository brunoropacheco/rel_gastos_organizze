from __future__ import annotations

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
    REVIEW_STATUS_CONFIRMED,
    REVIEW_STATUS_PENDING,
    map_pluggy_category,
)
from src.app.services.pluggy_client import (
    PluggyClient,
    PluggySyncError,
    amount_to_cents,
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
            f"skipped_historical={self.skipped_historical}"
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
    prev_tx_id: str,
    card_key: str,
    prev_installment: int,
    total_installments: int,
    merchant_key: str,
    amount_cents: int,
) -> Optional[Transaction]:
    """
    Busca no banco a parcela anterior confirmada correspondente para herança de
    categoria e status na projeção da parcela seguinte do Santander AA.

    Args:
        session: Sessão síncrona do SQLModel.
        prev_tx_id: UUID Pluggy da parcela anterior na última fatura fechada.
        card_key: Chave do cartão (`santander_aa`).
        prev_installment: Número da parcela anterior (`N`).
        total_installments: Total de parcelas (`T`).
        merchant_key: Estabelecimento normalizado.
        amount_cents: Valor em centavos da parcela anterior para desempate.

    Returns:
        Registro `Transaction` confirmado encontrado ou `None`.
    """
    by_ext = session.exec(
        select(Transaction).where(Transaction.external_id == prev_tx_id)
    ).first()
    if by_ext is not None:
        return by_ext if by_ext.review_status == REVIEW_STATUS_CONFIRMED else None

    stmt = select(Transaction).where(
        Transaction.card_key == card_key,
        Transaction.installment == prev_installment,
        Transaction.total_installments == total_installments,
        Transaction.review_status == REVIEW_STATUS_CONFIRMED,
        Transaction.external_id.is_(None),
    )
    candidates = [
        tx
        for tx in session.exec(stmt).all()
        if normalize_merchant_key(tx.description) == merchant_key
        and _amounts_compatible(tx.amount_cents, amount_cents)
    ]
    if not candidates:
        return None
    return min(candidates, key=lambda t: (abs(t.amount_cents - amount_cents), -(t.id or 0)))


def _sync_single_card(
    session: Session,
    *,
    spec: CardSyncSpec,
    bills: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    current_cycle_month: str,
) -> dict[str, int]:
    """
    Processa faturas e transações de um único cartão aplicando descarte, recorte
    temporal, upsert imutável pós-revisão, promoção in-place e projeção Santander.

    Args:
        session: Sessão síncrona do SQLModel (commit/rollback gerenciados pelo chamador).
        spec: Especificação do cartão (`santander_aa` ou `itau_azul`).
        bills: Faturas fechadas retornadas por `GET /bills`.
        transactions: Transações retornadas por `GET /v2/transactions`.
        current_cycle_month: Competência atual (`YYYY-MM`) pela regra do dia 10 em BRT.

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
    }

    bills_by_id: dict[str, dict[str, Any]] = {
        str(bill["id"]): bill for bill in bills if bill.get("id") is not None
    }
    last_bill_id, card_open_month = compute_card_open_month(bills, current_cycle_month)

    # 1. Ingestão das transações reais da fatura atual e futuras
    for raw_tx in transactions:
        external_id = str(raw_tx.get("id") or "").strip()
        if not external_id:
            continue

        metadata = extract_credit_card_metadata(raw_tx)
        raw_bill_id = metadata.get("billId")
        bill_id = str(raw_bill_id) if raw_bill_id is not None and str(raw_bill_id).strip() else None

        if bill_id is not None:
            bill = bills_by_id.get(bill_id)
            bill_month = extract_month(bill.get("dueDate")) if bill else extract_month(raw_tx.get("date"))
            if bill_month and bill_month < current_cycle_month:
                counters["skipped_historical"] += 1
                continue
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
                # No Santander AA, lançamentos PENDING são alocados ao mês aberto do cartão,
                # ignorando billForecastDate que frequentemente aponta para o mês anterior.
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
    if spec.enable_projection and last_bill_id is not None:
        open_invoice_date = month_to_invoice_datetime(card_open_month)

        # Transações reais já presentes no mês aberto disponíveis para pareamento 1-para-1.
        real_open_installments = [
            tx
            for tx in session.exec(
                select(Transaction).where(
                    Transaction.card_key == spec.card_key,
                    Transaction.is_projected == False,  # noqa: E712
                    Transaction.installment.is_not(None),
                    Transaction.total_installments.is_not(None),
                )
            ).all()
            if _same_invoice_month(tx.invoice_date, open_invoice_date)
        ]
        paired_real_ids: set[int] = set()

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

            # Idempotência: se a projeção já existe no banco, não duplicar.
            existing_proj = session.exec(
                select(Transaction).where(Transaction.projection_key == projection_key)
            ).first()
            if existing_proj is not None:
                continue

            # Evita duplicar se uma parcela real correspondente já chegou no mês aberto.
            matching_reals = [
                tx
                for tx in real_open_installments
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
                continue

            prev_confirmed = _find_previous_confirmed_installment(
                session,
                prev_tx_id=prev_tx_id,
                card_key=spec.card_key,
                prev_installment=inst_num,
                total_installments=total_inst,
                merchant_key=merchant_key,
                amount_cents=cents,
            )

            pluggy_category = str(prev_tx.get("category") or "").strip()[:100] or None
            if prev_confirmed is not None and prev_confirmed.category_name:
                review_status = REVIEW_STATUS_CONFIRMED
                category_name = prev_confirmed.category_name
                suggested_category = prev_confirmed.suggested_category or prev_confirmed.category_name
                reviewed_at = prev_confirmed.reviewed_at or datetime.now(timezone.utc)
                counters["projected_confirmed"] += 1
            else:
                suggested = map_pluggy_category(pluggy_category)
                review_status = REVIEW_STATUS_PENDING
                category_name = suggested
                suggested_category = suggested
                reviewed_at = None
                counters["projected_pending"] += 1

            proj_hash = f"proj:{hashlib.sha256(projection_key.encode('utf-8')).hexdigest()}"
            projected_tx = Transaction(
                description=description,
                amount_cents=cents,
                date=open_invoice_date,
                invoice_date=open_invoice_date,
                hash_signature=proj_hash,
                external_id=None,
                projection_key=projection_key,
                card_key=spec.card_key,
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
    Reúne os segredos configurados na aplicação para sanitização defensiva de logs.

    Args:
        Nenhum.

    Returns:
        Tupla de strings sensíveis que nunca devem aparecer em logs.
    """
    return (
        settings.pluggy_client_secret,
        settings.webhook_api_key,
        extract_url_password(settings.database_url),
    )


async def run_sync_and_reconcile(
    session: Session,
    *,
    client: Optional[PluggyClient] = None,
    reference_date: Optional[date] = None,
    emit_summary_log: bool = True,
) -> PluggySyncSummary:
    """
    Sincroniza faturas e transações dos cartões Santander AA e Itaú Azul via API
    pessoal do Meu Pluggy, com rollback isolado por cartão, sanitização de segredos
    e registro da telemetria estruturada `pluggy_sync_summary`.

    Args:
        session: Sessão síncrona ativa do SQLModel.
        client: Instância opcional de `PluggyClient` (útil para injeção em testes).
        reference_date: Data de referência opcional em BRT para cálculo do ciclo dia 10.
        emit_summary_log: Quando `True`, registra `pluggy_sync_summary` ao encerrar a
            varredura (`run_cron.py` usa `False` para emitir o log final único já com `telegram=`).

    Returns:
        Instância de `PluggySyncSummary` contendo status e contagens operacionais.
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
        extra_secrets=(
            settings.webhook_api_key,
            extract_url_password(settings.database_url),
        ),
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
