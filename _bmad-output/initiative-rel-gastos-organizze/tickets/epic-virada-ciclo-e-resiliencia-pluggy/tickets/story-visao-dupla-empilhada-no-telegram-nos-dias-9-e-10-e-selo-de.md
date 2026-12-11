---
id: 2
type: story
title: "Visão dupla empilhada no Telegram nos dias 9 e 10 e selo de fatura em /revisao"
parent: epic-virada-ciclo-e-resiliencia-pluggy
covers: [R5, R6, R7, R8, R9]
after: [1]
refined: true
hitl: false
risk: medium
---

# Visão dupla empilhada no Telegram nos dias 9 e 10 e selo de fatura em /revisao

## Description

Esta story entrega a camada de visibilidade da virada de ciclo no Telegram e na tela `/revisao`, apoiada na alocação realista e projeção antecipada da Story 1. Ela generaliza retrocompatibilmente `intel_service.py` para calcular burn-rate em centavos assinados para qualquer `target_cycle_month`, introduz o formatador de visão dupla empilhada em 1 única mensagem no Telegram nos dias 9 e 10 em BRT (tanto nos ciclos 07h/22h de `run_cron.py` quanto no disparo sob demanda em `report_service.py` / `POST /api/reports/telegram`) com cascata determinística garantindo `len(url) <= 3500` e telemetria `telegram_report_dispatch`, além de exibir `dd/mm · Fat. YYYY-MM` e o pill sutil `Próx. fatura` nos cards pendentes em `/revisao`.

## Requirements

1. **Burn-rate generalizado por competência `target_cycle_month` em centavos assinados** (R5, R6 / E07-FR-05, E07-M1, AD-4, AD-7)
   **Given** o banco contém transações Pluggy `confirmada` (incluindo compras positivas, parcelas projetadas antecipadas e estorno negativo `amount_cents < 0`) e itens `pendente`/`ignorada` distribuídos nas competências `"2026-12"` e `"2027-01"`
   **When** `get_current_month_spent()` e `calculate_burn_rate_velocity()` são chamados em `reference_date = date(2026, 12, 9)` (e `date(2026, 12, 10)`) tanto sem `target_cycle_month` (chamada legada) quanto com `target_cycle_month = "2026-12"` e `target_cycle_month = "2027-01"`, ou com `target_cycle_month` malformado (ex.: `"2026-13"`)
   **Then** chamadas sem `target_cycle_month` preservam 100% o comportamento atual (acrescentando apenas a chave `"cycle_month"` ao dict de retorno), e formatos inválidos levantam `ValueError`
   **And** para `target_cycle_month = "2027-01"` em `2026-12-09`, `days_remaining == 32` (em `2026-12-10`, `days_remaining == 31`; para `"2026-12"` em `2026-12-09`, `days_remaining == 1` e em `2026-12-10`, `days_remaining == 0`), somando exclusivamente transações Pluggy `confirmada` da competência alvo em centavos inteiros assinados sem `abs()` (estorno negativo abate categoria e total, `E07-INV-2`)
   **And** `cycle_reconciliation cycle=YYYY-MM ...` é emitido para cada competência calculada (registrando ambos os ciclos nos dias 9 e 10, `E07-M1`).

2. **Visão dupla empilhada nos dias 9 e 10 em BRT e preservação byte-a-byte dos demais dias** (R6 / E07-FR-05, AD-4, AD-7)
   **Given** `is_dual_cycle_window(reference_date)` avalia o dia do mês em BRT (`UTC-3`) e `generate_burn_rate_report()` prepara o relatório para envio nos ciclos agendados (`run_cron.run_jobs` às 07h/22h BRT) e no disparo sob demanda (`report_service.build_and_send_burn_rate_report` via `POST /api/reports/telegram`)
   **When** o disparo ocorre: (a) no dia `09/12` BRT com gastos/estornos nos dois ciclos; (b) no dia `10/12` às 22h BRT (`11/12 01h UTC`) com fatura atual estourada; (c) no dia `09/12` BRT com a próxima fatura ainda zerada (`total_spent_cents == 0`); e (d) em qualquer dia `1–8` ou `11–31` BRT
   **Then** nos dias 9 e 10 BRT, tanto `run_jobs()` quanto `build_and_send_burn_rate_report()` enviam **1 única mensagem empilhada** seguindo exatamente a anatomia e microcopy de `ux-epic-virada-ciclo-e-resiliencia-pluggy.md` e `EXPERIENCE.md`:
     - Cabeçalho `📊 *Virada de Ciclo — DD/MM*`
     - Bloco 1 `🔒 *Fatura Atual — <Mês>/<AAAA>* (fecha em 1d)` no dia 9 ou `(fecha hoje)` no dia 10, barra de 10 blocos, gasto/orçamento, saldo restante e subbloco `📌 *Atenção:*` (estouradas ordenadas do pior saldo para o menor + pressionadas `>= 80%` ordenadas por maior percentual, limite 6 linhas + `(+N outras)`; ou `✅ Nenhuma categoria estourada.`)
     - Bloco 2 `🚀 *Próxima Fatura — <Mês>/<AAAA>* (em andamento)`, barra de 10 blocos, comprometido/orçamento, `💵 Saldo: ... · ⏳ <N>d · 🎯 R$ .../dia`, `💳 Parcelados: <N> · ✅ Última parcela: <M>` e `📋 *Por categoria:*` sem barras Unicode (`- <Cat>: R$ X,XX livre` / `-R$ X,XX estourou`, ou `- Todas as <N> categorias ativas com 100% do limite livre.` quando zerada)
     - Linha de status geral respeitando a precedência determinística (ambas estouradas → apenas atual → apenas próxima → meta diária da próxima `< 0` → `🔥 Mantenha o foco!`)
   **And** nos dias `1–8` e `11–31` BRT, `format_telegram_message()` sem alertas produz exatamente o texto tradicional byte-a-byte (`📊 *Relatório Burn-down Diário* 📊`), mantendo 0 regressões (`E07-INV-5`).

3. **Teto seguro da URL GET CallMeBot (`<= 3.500` chars) e cascata determinística de compactação** (R7 / E07-FR-06, AD-4)
   **Given** `build_callmebot_url(user_alias, text)` monta a URL GET exata usando `urllib.parse.quote` com teto `MAX_CALLMEBOT_URL_LEN = 3500` e todas as 16–17 categorias de `FALLBACK_LIMITS` estão populadas (inclusive em cenários simulados com `max_url_len` reduzido ou com bloco de alerta Open Finance presente)
   **When** `format_dual_cycle_report()` (e a rede de segurança equivalente em `format_single_cycle_report()` / `format_telegram_message()`) formata o relatório
   **Then** no cenário normal com todas as categorias ativas, o Nível 0 (`compaction_level=0`, `compacted=False`) já satisfaz `len(build_callmebot_url(user, text)) <= 3500`
   **And** sempre que o comprimento exceder `max_url_len`, o formatador desce deterministicamente por seções inteiras — Nível 0 → Nível 1 (`📌 *Estouradas (atual):*` sem `>= 80%`) → Nível 2 (até 3 estouradas no Bloco 1 + `📋 *Com gasto (próxima):*` + `(+N categorias sem gasto)`) → Nível 3 (resumo executivo + `📋 Detalhes por categoria omitidos por limite de tamanho.`) — escolhendo o primeiro nível `<= max_url_len`
   **And** em nenhum nível há truncamento no meio de uma linha (`text[:N]`), e totais, saldos, meta diária, status geral e eventual bloco de alerta Open Finance são 100% preservados.

4. **Telemetria segura `telegram_report_dispatch` e preservação dos contratos de envio** (R9 / E07-M2, AD-4, AD-7)
   **Given** um relatório Telegram (modo `single` ou `dual`) é disparado por `run_cron.run_jobs()` ou por `report_service.build_and_send_burn_rate_report()` (`POST /api/reports/telegram`)
   **When** o envio conclui com sucesso ou erro
   **Then** o sistema registra o log estruturado `telegram_report_dispatch mode=<single|dual> cycles=<YYYY-MM[,YYYY-MM]> compaction_level=<0..3> compacted=<true|false> encoded_len=<int> alerts_count=<int> status=<ok|error>` sem expor `CALLMEBOT_USER`, texto da mensagem ou valores financeiros (`E07-INV-1`)
   **And** `POST /api/reports/telegram` mantém `_report_lock` (`HTTP 409`) e `build_and_send_burn_rate_report()` continua chamável sem argumentos, enquanto `run_cron.run_jobs()` mantém a invocação a `send_telegram_message` no namespace do módulo (preservando os monkeypatches de `tests/scripts/test_run_cron.py` e `tests/api/test_reports.py`, `AD-7`).

5. **Campos aditivos em `GET /api/reviews/pending` e selo `Fat. YYYY-MM` + pill `Próx. fatura` em `/revisao`** (R8 / E07-FR-07, AD-4, AD-7)
   **Given** existem transações pendentes no banco pertencentes ao ciclo atual em BRT (`2026-12`), à próxima fatura (`2027-01`, ex.: compra Santander dia 9 ou futura Itaú Azul) e um caso defensivo com `invoice_date = None`
   **When** um cliente autenticado (`X-API-Key`) consulta `GET /api/reviews/pending` e a interface mobile-first `/revisao` renderiza os cards (`360px`–`430px`)
   **Then** `PendingReviewsResponse` inclui o campo aditivo `current_cycle_month` (`YYYY-MM` em BRT) e cada `PendingTransactionItem` inclui `invoice_month` (`"YYYY-MM"` ou `None`), sem quebrar nenhum campo existente
   **And** `GET /revisao` retorna HTML SSR sem nenhuma transação ou fatura do banco embutida (`E07-INV-1`), define `.pill-next-invoice` em `SHARED_STYLES` reutilizando estritamente `--projected-bg`, `--projected-text` e `--projected-border` (contraste `~9.1:1`), exibe `dd/mm · Fat. YYYY-MM` em `.tx-date` (extraindo `YYYY-MM` sem deslocamento `-3h`, ou apenas `dd/mm` se `invoice_date` for nulo) e exibe o pill `<span class="pill pill-next-invoice" title="Entra na próxima fatura (YYYY-MM)">Próx. fatura</span>` exclusivamente quando `invoice_month > current_cycle_month`, na ordem fixa definida em `DESIGN.md`
   **And** `/transacoes`, `/limites`, a barra de 3 abas, o botão `"Gerar relatório no Telegram"` e o rodapé fixo `"Salvar tudo"` permanecem 100% inalterados.

## Boundaries

- Must not change: formato byte-a-byte do relatório Telegram nos dias `1–8` e `11–31` em BRT (sem alertas); silêncio absoluto do job horário `:30` (`--sync-only`, `E07-INV-4`); `_report_lock` (`HTTP 409`) em `src/app/api/reports.py`; proteção `X-API-Key` e SSR sem dados financeiros em `/revisao` e `/transacoes`; layout e funcionamento de `/transacoes`, `/limites` e `POST /api/reviews/batch`; schema Alembic `9b7d2e4c1a80` (zero migração).
- Fora desta story: envio de duas mensagens separadas nos dias 9–10; leitura de `GET /items/{itemId}`, `PluggyItemHealth`, `fetch_cards_health()`, geração real de alertas Open Finance e rebaixamento de `httpx`/`httpcore` (Story 3 — nesta story o parâmetro `health_alerts` já nasce opcional/preparado para integração limpa na Story 3); filtros de fatura em `/revisao`.

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-virada-ciclo-e-resiliencia-pluggy/epic-virada-ciclo-e-resiliencia-pluggy.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md, section Requirements (E07-FR-05..07), Rules, edge cases and failure modes and Instrumentation (E07-M1, E07-M2)
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/DESIGN.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#information-architecture
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#key-flows
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#state-patterns
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#voice-and-tone
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#accessibility-floor
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-virada-ciclo-e-resiliencia-pluggy/arch-epic-virada-ciclo-e-resiliencia-pluggy.md, section Story seam contracts (E07-S2), Component and state flows and Invariants and decisions (AD-4, AD-7)

## Notes

- Decision herdada do épico (2026-12-11): nos dias 9 e 10 BRT o relatório no Telegram é sempre **1 única mensagem resumida empilhada** com teto explícito `MAX_CALLMEBOT_URL_LEN = 3500` (nunca 2 mensagens separadas), e `GET /api/reviews/pending` expõe `current_cycle_month` como fonte única BRT do backend para o pill `Próx. fatura`.
- Nota de implementação (`AD-4`, `AD-7`): manter a função pública existente `format_telegram_message(stats, ...)` (nome vivo no codebase, não `format_burn_rate_report`) preservando 100% da compatibilidade com `tests/services/test_notify_service.py`.
