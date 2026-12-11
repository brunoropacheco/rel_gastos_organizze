from __future__ import annotations

import logging
import urllib.parse
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, Literal, Optional, Sequence

import httpx

from src.app.core.config import settings
from src.app.services.pluggy_categories import CARD_KEY_ITAU, CARD_KEY_SANTANDER
from src.app.services.pluggy_client import PluggyItemHealth

logger = logging.getLogger(__name__)

CALLMEBOT_ENDPOINT = "https://api.callmebot.com/text.php"
MAX_CALLMEBOT_URL_LEN: int = 3500
PT_BR_MONTH_ABBR: tuple[str, ...] = (
    "",
    "Jan",
    "Fev",
    "Mar",
    "Abr",
    "Mai",
    "Jun",
    "Jul",
    "Ago",
    "Set",
    "Out",
    "Nov",
    "Dez",
)
_CARD_ALERT_ORDER: dict[str, int] = {
    CARD_KEY_SANTANDER: 0,
    CARD_KEY_ITAU: 1,
}


@dataclass(frozen=True)
class FormattedTelegramReport:
    """Resultado estruturado da formatação do relatório Telegram para telemetria segura."""

    text: str
    mode: Literal["single", "dual"]
    cycles: tuple[str, ...]
    compaction_level: int
    compacted: bool
    encoded_len: int
    alerts_count: int


def _cents_to_brl(cents: int) -> str:
    """
    Formata um inteiro assinado em centavos para moeda BRL (`R$ 1.234,56` ou `-R$ 1.234,56`).

    Args:
        cents: Valor monetário em centavos inteiros assinados.

    Returns:
        String formatada em padrão brasileiro.
    """
    is_negative = cents < 0
    abs_cents = abs(cents)
    reais = abs_cents // 100
    centavos = abs_cents % 100
    reais_str = f"{reais:,}".replace(",", ".")
    val = f"R$ {reais_str},{centavos:02d}"
    return f"-{val}" if is_negative else val


def _format_category_label(cat_name: str) -> str:
    """
    Formata a chave de categoria para exibição legível no Telegram.

    Args:
        cat_name: Chave de categoria de `FALLBACK_LIMITS`.

    Returns:
        Rótulo capitalizado com espaços no lugar de underscores.
    """
    return str(cat_name).capitalize().replace("_", " ")


def _format_cycle_month_pt(cycle_month: str) -> str:
    """
    Converte `YYYY-MM` para rótulo curto em português (`Dez/2026`, `Jan/2027`).

    Args:
        cycle_month: Competência no formato `YYYY-MM`.

    Returns:
        String formatada `Mês/AAAA` ou a string original se fora do padrão.
    """
    parts = str(cycle_month or "").split("-")
    if len(parts) == 2 and parts[1].isdigit():
        month_num = int(parts[1])
        if 1 <= month_num <= 12:
            return f"{PT_BR_MONTH_ABBR[month_num]}/{parts[0]}"
    return cycle_month


def _progress_bar(spent_cents: int, budget_cents: int, length: int = 10) -> tuple[str, int]:
    """
    Monta uma barra textual proporcional de progresso e seu percentual inteiro.

    Args:
        spent_cents: Gasto líquido em centavos assinados.
        budget_cents: Orçamento total em centavos.
        length: Quantidade de blocos da barra (padrão `10`).

    Returns:
        Tupla `(barra_textual, percentual_inteiro)`.
    """
    pct = 0.0
    if budget_cents > 0:
        pct = min(1.0, max(0.0, spent_cents / budget_cents))
    filled = int(length * pct)
    return "█" * filled + "░" * (length - filled), int(pct * 100)


def is_dual_cycle_window(reference_date: date) -> bool:
    """
    Indica se a data em BRT está na janela de virada de visão dupla (dias 9 e 10).

    Args:
        reference_date: Data de referência em BRT (`UTC-3`).

    Returns:
        `True` exclusivamente nos dias 9 e 10 do mês; `False` nos demais dias.
    """
    return reference_date.day in (9, 10)


def build_callmebot_url(user_alias: str, text: str) -> str:
    """
    Monta a URL GET do CallMeBot usando `urllib.parse.quote` como fonte única de
    medição de tamanho para prevenção de HTTP 414.

    Args:
        user_alias: Identificador do usuário CallMeBot (`CALLMEBOT_USER`).
        text: Conteúdo textual completo da mensagem.

    Returns:
        URL GET completa pronta para requisição.
    """
    encoded_user = urllib.parse.quote(user_alias)
    encoded_text = urllib.parse.quote(text)
    return f"{CALLMEBOT_ENDPOINT}?user={encoded_user}&text={encoded_text}"


def _filter_active_alerts(
    health_alerts: Optional[Sequence[PluggyItemHealth]],
) -> list[PluggyItemHealth]:
    """
    Filtra apenas snapshots em alerta e ordena deterministicamente (`Santander AA`
    antes de `Itaú Azul`).

    Args:
        health_alerts: Sequência opcional de `PluggyItemHealth`.

    Returns:
        Lista ordenada contendo exclusivamente itens com `is_alert == True`.
    """
    if not health_alerts:
        return []
    active = [h for h in health_alerts if h.is_alert]
    return sorted(active, key=lambda h: (_CARD_ALERT_ORDER.get(h.card_key, 99), h.card_label))


def format_health_alert_block(health_alerts: Sequence[PluggyItemHealth]) -> str:
    """
    Formata o bloco conciso `⚠️ *Sincronização Open Finance:*` para o rodapé do
    Telegram ordenando `Santander AA` antes de `Itaú Azul`, sem expor `itemId`
    nem códigos técnicos crus da Pluggy.

    Args:
        health_alerts: Sequência de snapshots de saúde (itens não-alerta são ignorados).

    Returns:
        Texto formatado do bloco ou string vazia se não houver alertas ativos.
    """
    active = _filter_active_alerts(health_alerts)
    if not active:
        return ""

    lines = ["⚠️ *Sincronização Open Finance:*"]
    for item in active:
        if item.alert_reason == "auth_error":
            lines.append(
                f"- {item.card_label}: erro de conexão/consentimento (reconecte no Meu Pluggy)."
            )
        elif item.alert_reason == "stale":
            hours_int = int(round(item.stale_hours or 0.0))
            lines.append(
                f"- {item.card_label}: há {hours_int}h sem atualizar (abra o Meu Pluggy)."
            )
        else:
            lines.append(
                f"- {item.card_label}: sincronização indisponível (verifique no Meu Pluggy)."
            )
    return "\n".join(lines)


def _render_single_cycle_body(
    stats: Dict[str, Any],
    *,
    level: int = 0,
) -> str:
    """
    Renderiza o corpo do relatório de fatura única com suporte a rede de segurança
    progressiva (`level=0` preserva byte-a-byte o formato clássico).

    Args:
        stats: Dicionário retornado por `calculate_burn_rate_velocity`.
        level: Nível de compactação (`0` completo clássico .. `3` resumo executivo).

    Returns:
        Texto formatado do corpo do relatório único.
    """
    t_budget = stats.get("total_budget_cents", 0)
    t_spent = stats.get("total_spent_cents", 0)
    fixed = stats.get("projected_fixed_expenses_cents", 0)
    rem = stats.get("remaining_budget_cents", 0)
    days = stats.get("days_remaining", 0)
    target = stats.get("daily_target_cents", 0)

    bar, pct_int = _progress_bar(t_spent, t_budget, length=10)

    msg = (
        "📊 *Relatório Burn-down Diário* 📊\n"
        "\n"
        f"Progresso: [{bar}] {pct_int}%\n"
        f"💰 Orçamento Total: {_cents_to_brl(t_budget)}\n"
        f"💸 Total Gasto: {_cents_to_brl(t_spent)}\n"
        f"📉 Gastos Fixos Proj.: {_cents_to_brl(fixed)}\n"
        f"💵 Saldo Restante: {_cents_to_brl(rem)}\n"
        "\n"
        f"⏳ Dias Restantes: {days}\n"
        f"🎯 Meta Diária: {_cents_to_brl(target)}\n"
        "\n"
        f"💳 Transações Parceladas: {stats.get('qtde_parcelado', 0)}\n"
        f"✅ Na última parcela: {stats.get('qtde_ultima_parcela', 0)}\n"
    )

    categories_data = stats.get("categories_data", {})
    if categories_data:
        if level == 0:
            msg += "\n📋 *Por Categoria:*"
            for cat_name, c_data in categories_data.items():
                c_limit = c_data["limit_cents"]
                c_spent = c_data["spent_cents"]
                c_rem = c_data["remaining_cents"]
                c_bar, _ = _progress_bar(c_spent, c_limit, length=5)
                cat_name_fmt = _format_category_label(cat_name)
                msg += f"\n[{c_bar}] {cat_name_fmt}: {_cents_to_brl(c_rem)} livre"
        elif level == 1:
            msg += "\n📋 *Por Categoria:*"
            for cat_name, c_data in categories_data.items():
                c_rem = c_data["remaining_cents"]
                cat_name_fmt = _format_category_label(cat_name)
                msg += f"\n- {cat_name_fmt}: {_cents_to_brl(c_rem)} livre"
        elif level == 2:
            with_activity = [
                (cat_name, c_data)
                for cat_name, c_data in categories_data.items()
                if c_data["spent_cents"] != 0 or c_data["remaining_cents"] < 0
            ]
            zero_count = len(categories_data) - len(with_activity)
            if with_activity:
                msg += "\n📋 *Com gasto:*"
                for cat_name, c_data in with_activity:
                    c_rem = c_data["remaining_cents"]
                    cat_name_fmt = _format_category_label(cat_name)
                    msg += f"\n- {cat_name_fmt}: {_cents_to_brl(c_rem)} livre"
                if zero_count > 0:
                    msg += f"\n(+{zero_count} categorias sem gasto)"
        else:
            msg += "\n📋 Detalhes por categoria omitidos por limite de tamanho."

    if rem < 0:
        msg += "\n\n🚨 *ALERTA:* Você ultrapassou o orçamento!"
    elif target < 0:
        msg += "\n\n⚠️ *CUIDADO:* Meta diária negativa."
    else:
        msg += "\n\n🔥 Mantenha o foco!"

    return msg


def format_single_cycle_report(
    stats: Dict[str, Any],
    *,
    cycle_month: str = "",
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    max_url_len: int = MAX_CALLMEBOT_URL_LEN,
    user_alias: Optional[str] = None,
) -> FormattedTelegramReport:
    """
    Formata o relatório de fatura única (dias 1–8 e 11–31 BRT) preservando
    byte-a-byte o layout clássico quando não há alertas e aplicando rede de
    segurança progressiva somente quando a URL ultrapassa `max_url_len`.

    Args:
        stats: Dicionário retornado por `calculate_burn_rate_velocity`.
        cycle_month: Competência `YYYY-MM` do ciclo calculado.
        health_alerts: Alertas opcionais de saúde dos itens Pluggy.
        max_url_len: Teto seguro de caracteres da URL GET do CallMeBot.
        user_alias: Usuário CallMeBot opcional para medição exata da URL.

    Returns:
        Instância `FormattedTelegramReport` pronta para envio e telemetria.
    """
    effective_user = user_alias if user_alias is not None else (settings.callmebot_user or "")
    active_alerts = _filter_active_alerts(health_alerts)
    alert_block = format_health_alert_block(active_alerts)
    resolved_cycle = cycle_month or str(stats.get("cycle_month") or "")

    # Sem alertas, preserva 100% byte-a-byte o formato clássico (E07-INV-5).
    if not alert_block:
        text = _render_single_cycle_body(stats, level=0)
        encoded_len = len(build_callmebot_url(effective_user, text))
        return FormattedTelegramReport(
            text=text,
            mode="single",
            cycles=(resolved_cycle,) if resolved_cycle else (),
            compaction_level=0,
            compacted=False,
            encoded_len=encoded_len,
            alerts_count=0,
        )

    chosen_text = ""
    chosen_level = 3
    chosen_len = 0
    for level in (0, 1, 2, 3):
        body = _render_single_cycle_body(stats, level=level)
        candidate = f"{body}\n\n{alert_block}"
        encoded_len = len(build_callmebot_url(effective_user, candidate))
        chosen_text = candidate
        chosen_level = level
        chosen_len = encoded_len
        if encoded_len <= max_url_len:
            break

    return FormattedTelegramReport(
        text=chosen_text,
        mode="single",
        cycles=(resolved_cycle,) if resolved_cycle else (),
        compaction_level=chosen_level,
        compacted=chosen_level > 0,
        encoded_len=chosen_len,
        alerts_count=len(active_alerts),
    )


def format_telegram_message(
    stats: Dict[str, Any],
    *,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    max_url_len: int = MAX_CALLMEBOT_URL_LEN,
    user_alias: Optional[str] = None,
) -> str:
    """
    Formata as estatísticas financeiras em uma mensagem textual legível com emojis
    para envio via Telegram, preservando byte-a-byte o relatório de fatura única
    nos dias 1–8 e 11–31 e anexando o bloco opcional de saúde Open Finance no rodapé.

    Args:
        stats: Dicionário retornado por `intel_service.calculate_burn_rate_velocity`.
        health_alerts: Snapshots opcionais de saúde Pluggy para rodapé.
        max_url_len: Teto seguro da URL GET do CallMeBot.
        user_alias: Usuário CallMeBot opcional para medição exata.

    Returns:
        String da mensagem formatada pronta para envio.
    """
    return format_single_cycle_report(
        stats,
        health_alerts=health_alerts,
        max_url_len=max_url_len,
        user_alias=user_alias,
    ).text


def _render_dual_cycle_text(
    current_cycle_data: Dict[str, Any],
    next_cycle_data: Dict[str, Any],
    *,
    reference_date: date,
    current_cycle_month: str,
    next_cycle_month: str,
    alert_block: str,
    level: int,
) -> str:
    """
    Monta o texto empilhado da visão dupla (dias 9 e 10 BRT) para um nível específico
    da cascata determinística de compactação (`0` a `3`).

    Args:
        current_cycle_data: Burn-rate da fatura atual (fechando).
        next_cycle_data: Burn-rate da próxima fatura (em andamento).
        reference_date: Data de referência em BRT (dia 9 ou 10).
        current_cycle_month: Competência `YYYY-MM` da fatura atual.
        next_cycle_month: Competência `YYYY-MM` da próxima fatura.
        alert_block: Bloco opcional de alertas Open Finance (sempre preservado).
        level: Nível de compactação (`0`, `1`, `2` ou `3`).

    Returns:
        Mensagem completa empilhada pronta para medição de URL e envio.
    """
    cur_label = _format_cycle_month_pt(current_cycle_month)
    next_label = _format_cycle_month_pt(next_cycle_month)
    closing_tag = "fecha em 1d" if reference_date.day == 9 else "fecha hoje"

    # Bloco 1 — Fatura Atual
    cur_budget = current_cycle_data.get("total_budget_cents", 0)
    cur_spent = current_cycle_data.get("total_spent_cents", 0)
    cur_rem = current_cycle_data.get("remaining_budget_cents", 0)
    cur_bar, cur_pct = _progress_bar(cur_spent, cur_budget, length=10)

    lines: list[str] = [
        f"📊 *Virada de Ciclo — {reference_date.day:02d}/{reference_date.month:02d}*",
        "",
        f"🔒 *Fatura Atual — {cur_label}* ({closing_tag})",
        f"[{cur_bar}] {cur_pct}% · Gasto: {_cents_to_brl(cur_spent)} / {_cents_to_brl(cur_budget)}",
        f"💵 Saldo restante: {_cents_to_brl(cur_rem)}",
    ]

    cur_cats: dict[str, dict[str, int]] = current_cycle_data.get("categories_data", {})
    overrun_cur = sorted(
        [(k, v) for k, v in cur_cats.items() if v["remaining_cents"] < 0],
        key=lambda kv: (kv[1]["remaining_cents"], kv[0]),
    )
    pressured_cur = sorted(
        [
            (k, v)
            for k, v in cur_cats.items()
            if v["limit_cents"] > 0
            and v["remaining_cents"] >= 0
            and (v["spent_cents"] / v["limit_cents"]) >= 0.80
        ],
        key=lambda kv: (-(kv[1]["spent_cents"] / kv[1]["limit_cents"]), kv[0]),
    )

    if level == 0:
        attention_lines: list[str] = []
        for cat_name, c_data in overrun_cur:
            attention_lines.append(
                f"- {_format_category_label(cat_name)}: {_cents_to_brl(c_data['remaining_cents'])} estourou"
            )
        for cat_name, c_data in pressured_cur:
            attention_lines.append(
                f"- {_format_category_label(cat_name)}: {_cents_to_brl(c_data['remaining_cents'])} livre"
            )
        if attention_lines:
            lines.append("📌 *Atenção:*")
            lines.extend(attention_lines[:6])
            if len(attention_lines) > 6:
                lines.append(f"(+{len(attention_lines) - 6} outras)")
        else:
            lines.append("✅ Nenhuma categoria estourada.")
    elif level == 1:
        if overrun_cur:
            lines.append("📌 *Estouradas (atual):*")
            for cat_name, c_data in overrun_cur:
                lines.append(
                    f"- {_format_category_label(cat_name)}: {_cents_to_brl(c_data['remaining_cents'])}"
                )
    elif level == 2:
        if overrun_cur:
            lines.append("📌 *Estouradas (atual):*")
            for cat_name, c_data in overrun_cur[:3]:
                lines.append(
                    f"- {_format_category_label(cat_name)}: {_cents_to_brl(c_data['remaining_cents'])}"
                )
            if len(overrun_cur) > 3:
                lines.append(f"(+{len(overrun_cur) - 3} estouradas)")

    # Bloco 2 — Próxima Fatura
    next_budget = next_cycle_data.get("total_budget_cents", 0)
    next_spent = next_cycle_data.get("total_spent_cents", 0)
    next_rem = next_cycle_data.get("remaining_budget_cents", 0)
    next_days = next_cycle_data.get("days_remaining", 0)
    next_target = next_cycle_data.get("daily_target_cents", 0)
    next_parc = next_cycle_data.get("qtde_parcelado", 0)
    next_ult = next_cycle_data.get("qtde_ultima_parcela", 0)
    next_bar, next_pct = _progress_bar(next_spent, next_budget, length=10)

    lines.extend(
        [
            "",
            f"🚀 *Próxima Fatura — {next_label}* (em andamento)",
            f"[{next_bar}] {next_pct}% · Comprometido: {_cents_to_brl(next_spent)} / {_cents_to_brl(next_budget)}",
            f"💵 Saldo: {_cents_to_brl(next_rem)} · ⏳ {next_days}d · 🎯 {_cents_to_brl(next_target)}/dia",
            f"💳 Parcelados: {next_parc} · ✅ Última parcela: {next_ult}",
        ]
    )

    next_cats: dict[str, dict[str, int]] = next_cycle_data.get("categories_data", {})
    sorted_next_cats = sorted(next_cats.items(), key=lambda kv: kv[0])
    all_next_zero = next_spent == 0 and all(v["spent_cents"] == 0 for _, v in sorted_next_cats)

    if level in (0, 1):
        if sorted_next_cats:
            lines.append("📋 *Por categoria:*")
            if all_next_zero:
                lines.append(
                    f"- Todas as {len(sorted_next_cats)} categorias ativas com 100% do limite livre."
                )
            else:
                for cat_name, c_data in sorted_next_cats:
                    c_rem = c_data["remaining_cents"]
                    suffix = "estourou" if c_rem < 0 else "livre"
                    lines.append(
                        f"- {_format_category_label(cat_name)}: {_cents_to_brl(c_rem)} {suffix}"
                    )
    elif level == 2:
        if sorted_next_cats:
            if all_next_zero:
                lines.append("📋 *Por categoria:*")
                lines.append(
                    f"- Todas as {len(sorted_next_cats)} categorias ativas com 100% do limite livre."
                )
            else:
                active_next = [
                    (k, v)
                    for k, v in sorted_next_cats
                    if v["spent_cents"] != 0 or v["remaining_cents"] < 0
                ]
                zero_count = len(sorted_next_cats) - len(active_next)
                if active_next:
                    lines.append("📋 *Com gasto (próxima):*")
                    for cat_name, c_data in active_next:
                        c_rem = c_data["remaining_cents"]
                        suffix = "estourou" if c_rem < 0 else "livre"
                        lines.append(
                            f"- {_format_category_label(cat_name)}: {_cents_to_brl(c_rem)} {suffix}"
                        )
                    if zero_count > 0:
                        lines.append(f"(+{zero_count} categorias sem gasto)")
    else:
        lines.append("📋 Detalhes por categoria omitidos por limite de tamanho.")

    # Rodapé de status geral (precedência exata de EXPERIENCE.md)
    if cur_rem < 0 and next_rem < 0:
        status_line = "🚨 *ALERTA:* Fatura atual e próxima ultrapassaram o orçamento!"
    elif cur_rem < 0:
        status_line = "🚨 *ALERTA:* Fatura atual ultrapassou o orçamento!"
    elif next_rem < 0:
        status_line = "🚨 *ALERTA:* Próxima fatura já ultrapassou o orçamento!"
    elif next_target < 0:
        status_line = "⚠️ *CUIDADO:* Meta diária da próxima fatura está negativa."
    else:
        status_line = "🔥 Mantenha o foco!"

    lines.extend(["", status_line])

    if alert_block:
        lines.extend(["", alert_block])

    return "\n".join(lines)


def format_dual_cycle_report(
    current_cycle_data: Dict[str, Any],
    next_cycle_data: Dict[str, Any],
    *,
    reference_date: date,
    current_cycle_month: str,
    next_cycle_month: str,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    max_url_len: int = MAX_CALLMEBOT_URL_LEN,
    user_alias: Optional[str] = None,
) -> FormattedTelegramReport:
    """
    Monta 1 única mensagem empilhada (Bloco 1 Fatura Atual + Bloco 2 Próxima Fatura +
    status geral + bloco opcional de saúde Open Finance) para os dias 9 e 10 em BRT,
    aplicando a cascata determinística Nível 0 -> Nível 1 -> Nível 2 -> Nível 3 até
    satisfazer `len(build_callmebot_url(user, text)) <= max_url_len`.

    Args:
        current_cycle_data: Estatísticas da fatura atual (`calculate_burn_rate_velocity`).
        next_cycle_data: Estatísticas da próxima fatura (`calculate_burn_rate_velocity`).
        reference_date: Data de referência em BRT (dia 9 ou 10).
        current_cycle_month: Competência `YYYY-MM` da fatura atual.
        next_cycle_month: Competência `YYYY-MM` da próxima fatura.
        health_alerts: Snapshots opcionais de saúde Pluggy para rodapé.
        max_url_len: Teto seguro da URL GET do CallMeBot (padrão `3500`).
        user_alias: Usuário CallMeBot opcional para medição exata.

    Returns:
        Instância `FormattedTelegramReport` pronta para envio e telemetria.
    """
    effective_user = user_alias if user_alias is not None else (settings.callmebot_user or "")
    active_alerts = _filter_active_alerts(health_alerts)
    alert_block = format_health_alert_block(active_alerts)

    chosen_text = ""
    chosen_level = 3
    chosen_len = 0
    for level in (0, 1, 2, 3):
        candidate = _render_dual_cycle_text(
            current_cycle_data,
            next_cycle_data,
            reference_date=reference_date,
            current_cycle_month=current_cycle_month,
            next_cycle_month=next_cycle_month,
            alert_block=alert_block,
            level=level,
        )
        encoded_len = len(build_callmebot_url(effective_user, candidate))
        chosen_text = candidate
        chosen_level = level
        chosen_len = encoded_len
        if encoded_len <= max_url_len:
            break

    return FormattedTelegramReport(
        text=chosen_text,
        mode="dual",
        cycles=(current_cycle_month, next_cycle_month),
        compaction_level=chosen_level,
        compacted=chosen_level > 0,
        encoded_len=chosen_len,
        alerts_count=len(active_alerts),
    )


async def send_telegram_message(text: str) -> bool:
    """
    Envia uma mensagem via CallMeBot API (Telegram) sem jamais registrar
    `CALLMEBOT_USER` nem o conteúdo do relatório financeiro em logs de erro.

    Args:
        text: Texto completo da mensagem.

    Returns:
        `True` se enviado com sucesso; `False` caso contrário.
    """
    if not text:
        logger.error("Tentativa de enviar mensagem vazia.")
        return False

    user_alias = settings.callmebot_user
    if not user_alias:
        logger.error("Credencial (usuário) do CallMeBot ausente.")
        return False

    url = build_callmebot_url(user_alias, text)

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=10.0)
            response.raise_for_status()

            if "error" in response.text.lower():
                logger.error("CallMeBot retornou 200 OK mas reportou um erro no payload.")
                return False

            logger.info("Mensagem Telegram enviada com sucesso.")
            return True
    except httpx.RequestError:
        # Loga apenas o endpoint base, jamais a query string com user= ou text= (AD-6 / E07-INV-1).
        logger.error(
            "Falha de conexão ao enviar Telegram para %s (query string omitida).",
            CALLMEBOT_ENDPOINT,
        )
        return False
    except httpx.HTTPStatusError as exc:
        logger.error(
            "Erro HTTP %s ao enviar Telegram para %s (query string omitida).",
            exc.response.status_code,
            CALLMEBOT_ENDPOINT,
        )
        return False
    except Exception:
        logger.error("Erro inesperado ao enviar Telegram (dados censurados).")
        return False
