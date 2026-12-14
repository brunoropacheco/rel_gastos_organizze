---
id: 1
type: story
title: "Corte real do dia 8, reconciliação da fatura recém-fechada e projeção resiliente do Santander AA"
parent: epic-virada-ciclo-e-resiliencia-pluggy
covers: [R1, R2, R3, R4, R5]
after: []
refined: true
hitl: false
risk: medium
---

# Corte real do dia 8, reconciliação da fatura recém-fechada e projeção resiliente do Santander AA

## Description

Esta story blinda o motor de ingestão e projeção em `src/app/services/sync_service.py` para a janela de virada mensal (dias 8 a 13 em BRT) sem qualquer migração Alembic (`AD-5`). Ela introduz a alocação de transações `PENDING` do Santander AA pelo corte real do dia 8 em BRT (mantendo Itaú Azul 100% intocado), habilita a janela de reconciliação da fatura recém-fechada (`prev_cycle_month`) pela verdade oficial de `/bills` com proteção anti-backfill (`E07-OQ-2`), entrega projeção antecipada resiliente de parcelas recorrentes `N+1/T` com deduplicação forte em 3 camadas e corrige a herança de confirmação em `_find_previous_confirmed_installment` após mudança de `external_id`, emitindo a telemetria estendida `pluggy_sync_summary` (`E07-M1`).

## Requirements

1. **Alocação de `PENDING` do Santander AA pelo corte real do dia 8 em BRT e Itaú Azul intocado** (R1 / E07-FR-01, AD-1, AD-7)
   **Given** o motor de sincronização processa transações `PENDING` (`billId is None`) do Santander AA e do Itaú Azul com `card_open_month = "2026-12"` — incluindo compras do Santander AA em `2026-12-08 23:30 BRT` (`2026-12-09T02:30:00Z`), `2026-12-09 00:15 BRT` (`2026-12-09T03:15:00Z`), uma compra atrasada de `2026-11-05 12:00 BRT`, uma transação `PENDING` sem campo `date` válido, e uma compra do Itaú Azul em `2026-12-09` com `billForecastDate = "2026-12-10"`
   **When** `compute_santander_pending_invoice_month()` e `_sync_single_card()` executam
   **Then** a compra Santander de `2026-12-08 23:30 BRT` (`day=8` em BRT, embora já dia 9 em UTC) é alocada em `"2026-12"`, a compra de `2026-12-09 00:15 BRT` (`day=9` em BRT) avança para `"2027-01"` (tratando virada de ano), a compra atrasada de `2026-11-05` respeita o piso `max(card_open_month, tx_cycle_month) == "2026-12"` e o lançamento sem `date` válido usa fallback direto `"2026-12"`
   **And** o helper normaliza datetimes naive para `timezone.utc` antes de converter para `BRT (UTC-3)` (compatibilidade SQLite + PostgreSQL)
   **And** o Itaú Azul permanece integralmente regido por `billForecastDate >= card_open_month` (alocando a compra de `09/12` em `"2026-12"`, sem aplicar o corte do dia 8 e sem projeção artificial, `E07-INV-5`).

2. **Verdade oficial de `/bills` no fechamento, janela `prev_cycle_month` e regra anti-backfill (`E07-OQ-2`)** (R2, R5 / E07-FR-02, E07-M1, AD-2)
   **Given** a data de referência é `2026-12-12` em BRT (`current_cycle_month = "2027-01"`, `prev_cycle_month = "2026-12"` calculado por `subtract_one_month()`) e o banco já possui: (a) uma compra confirmada com `external_id = "ext-fronteira"` preliminarmente alocada em `"2027-01"` com `category_name`, `suggested_category`, `review_status = "confirmada"` e `reviewed_at` gravados; (b) uma parcela projetada Santander AA `2/6` em `"2026-12"` já revisada; e (c) `/bills` traz a fatura recém-fechada de `"2026-12"` contendo `"ext-fronteira"`, a parcela real `2/6` e uma transação inédita `"ext-inedita-prev"`, além de uma fatura antiga de `"2026-11"` (`< prev_cycle_month`) e uma compra de fronteira (`08/12 23:50 BRT`, inicialmente `"2026-12"`) que fechou oficialmente em `"2027-01"`
   **When** `_sync_single_card()` reconcilia as transações com `billId != None`
   **Then** `"ext-fronteira"` tem `invoice_date` corrigido oficialmente para `"2026-12"` (incrementando `invoice_date_corrected` e `reconciled`) preservando 100% intactos `category_name`, `suggested_category`, `review_status` e `reviewed_at` (`E07-INV-3`)
   **And** a projeção `2/6` de `"2026-12"` é promovida in-place (`source = "pluggy"`, `is_projected = False`, `projection_key = None`, `invoice_date` oficial) preservando integralmente sua revisão (`reconciled += 1`)
   **And** `"ext-inedita-prev"` (`bill_month == prev_cycle_month` sem registro nem projeção correspondente) **não** é inserida como `pendente` (evitando pendências órfãs invisíveis ao filtro de `/revisao`) e é contabilizada em `skipped_historical += 1`, assim como todos os lançamentos de `"2026-11"` (`< prev_cycle_month`)
   **And** a compra de fronteira que fechou oficialmente em `"2027-01"` tem `invoice_date` corrigido para `"2027-01"` (`invoice_date_corrected += 1`) preservando sua revisão.

3. **Projeção antecipada resiliente do Santander AA e deduplicação forte em 3 camadas** (R3, R5 / E07-FR-03, E07-M1, AD-3)
   **Given** o cartão Santander AA (`enable_projection = True`) possui parcelas ativas (`1 <= installment < total_installments`, `source in PLUGGY_SOURCES`) no PostgreSQL em `"2026-12"` — incluindo uma parcela `2/6` confirmada, uma `1/4` pendente, uma `2/5` marcada como `ignorada`, um estorno parcelado negativo (`amount_cents < 0`) e duas compras gêmeas do mesmo lojista no mesmo valor — e `/bills` de `"2026-12"` ainda não fechou (`card_open_month = "2026-12"`)
   **When** `_sync_single_card()` executa: (a) em `2026-12-09` BRT (janela dias 9–10, `next_cycle_month = "2027-01"`); (b) em `2026-12-11` BRT (atraso de `/bills`, `card_open_month < current_cycle_month`); e (c) posteriormente em `2026-12-13` BRT quando `/bills` de `"2026-12"` finalmente fecha com novos `prev_tx_id` (e novamente quando a parcela real chegar no fechamento seguinte)
   **Then** em (a) e (b) o motor cria projeções antecipadas em `"2027-01"` (incrementando `projected_early`), herdando `confirmada` + `category_name` + `suggested_category` + `reviewed_at` da parcela `2/6` confirmada (`projected_confirmed += 1`), criando a `2/4` como `pendente` (`projected_pending += 1`), criando exatamente 2 projeções para as duas compras gêmeas (pareamento 1-para-1), e **não** projetando a parcela `ignorada` nem o estorno negativo (`amount_cents <= 0`)
   **And** em (c) e em re-syncs subsequentes, a deduplicação forte em 3 camadas (Camada 1: `projection_key`; Camada 2: parcela real 1-para-1 em `target_month`; Camada 3: projeção existente 1-para-1 por `(card_key, installment, total_installments, invoice_month, merchant_key, _amounts_compatible)`) reconhece todas as projeções antecipadas já existentes resultando em **0 duplicidades** (`count == 1` por compra, `count == 2` para as gêmeas) e posterior promoção in-place limpa quando a parcela real for postada.

4. **Herança resiliente de categoria e confirmação sem `external_id IS NULL`** (R4 / E07-FR-04, AD-3)
   **Given** o banco contém para o Santander AA: (a) uma parcela `1/6` confirmada com `external_id = "uuid-pending"` (não nulo!), `category_name = "compras"` e `suggested_category = "outros"`; e (b) uma parcela `1/4` com `external_id = "uuid-ign"` marcada explicitamente como `review_status = "ignorada"`
   **When** `_find_previous_confirmed_installment()` e o fluxo de projeção pós-`/bills` executam recebendo respectivamente `prev_tx_id = "uuid-posted"` (UUID alterado pela Pluggy de `PENDING` para `POSTED` para `1/6`) e `prev_tx_id = "uuid-ign"` (mesmo UUID da `1/4` ignorada), informando `prev_invoice_month`
   **Then** para a parcela `2/6`, o fallback sem a restrição `Transaction.external_id.is_(None)` localiza a parcela `1/6` confirmada (priorizando `prev_invoice_month`, menor diferença absoluta de centavos e maior `id`) e projeta `2/6` já como `review_status = "confirmada"` herdando `category_name = "compras"` e `suggested_category = "outros"`
   **And** para a parcela `2/4`, como `by_ext` existe com `review_status != "confirmada"`, `_find_previous_confirmed_installment()` retorna `None` imediatamente, impedindo auto-confirmação indevida (nasce `pendente`).

5. **Telemetria estendida `pluggy_sync_summary` e retrocompatibilidade total (`E07-M1`, `AD-7`)** (R5 / E07-M1, AD-7)
   **Given** `PluggySyncSummary` consolida os contadores retornados por `_sync_single_card()` durante uma varredura completa ou parcial
   **When** `PluggySyncSummary.to_log_line()` formata o log operacional
   **Then** todas as chaves anteriores são preservadas na mesma ordem e prefixo (`pluggy_sync_summary status=... cards=... inserted_pending=... projected_confirmed=... projected_pending=... reconciled=... skipped_payments=... skipped_phantoms=... skipped_historical=...`), com os novos campos estritamente aditivos `projected_early=<int> invoice_date_corrected=<int>` anexados ao final (antes do eventual `telegram=<ok|error>`) sem credenciais nem valores individuais
   **And** os novos parâmetros opcionais (`reference_date=None` em `_sync_single_card`, `prev_invoice_month=None` em `_find_previous_confirmed_installment`) mantêm 100% de compatibilidade com chamadores e testes existentes (`pytest tests/` integralmente verde).

## Boundaries

- Must not change: alocação de transações do Itaú Azul via `billForecastDate` (sem corte do dia 8 e sem projeção artificial); schema Alembic `9b7d2e4c1a80` (zero migração); isolamento de `source="webhook"`; imutabilidade pós-revisão (`E07-INV-3`); aritmética em centavos inteiros assinados (`E07-INV-2`); comportamento de `/revisao`, `/transacoes`, `/limites`, `intel_service.py`, `notify_service.py`, `report_service.py` e `run_cron.py`.
- Fora desta story: cálculo de burn-rate por `target_cycle_month`, visão dupla no Telegram nos dias 9–10 e selo `Fat. YYYY-MM` em `/revisao` (Story 2); leitura de `GET /items/{itemId}`, alertas de saúde Open Finance e rebaixamento de loggers `httpx`/`httpcore` (Story 3); matching heurístico por descrição para transações não-projetadas em `prev_cycle_month` cuja `external_id` tenha mudado (limitação explícita e determinística de `AD-2` / `E07-OQ-2`).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-virada-ciclo-e-resiliencia-pluggy/epic-virada-ciclo-e-resiliencia-pluggy.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md, section Requirements (E07-FR-01..04), Rules, edge cases and failure modes and Instrumentation (E07-M1)
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-virada-ciclo-e-resiliencia-pluggy/arch-epic-virada-ciclo-e-resiliencia-pluggy.md, section Story seam contracts (E07-S1), Data schema and migrations, Component and state flows and Invariants and decisions (AD-1, AD-2, AD-3, AD-7)

## Notes

- Decision herdada do épico (2026-12-11): `E07-OQ-2` fechada via `AD-2` — na janela `bill_month == prev_cycle_month`, reconciliar apenas `existing_tx` por `external_id` e promover projeções correspondentes in-place, descartando transações inéditas como `skipped_historical` para preservar compatibilidade com `_pending_cycle_filter()` de `/revisao` e com o teste existente `test_sync_temporal_cutoff_filters_signed_cents_and_itau_forecast`.
- Nota de verificação (`arch-epic-virada-ciclo-e-resiliencia-pluggy.md`, seção *Security, telemetry and verification plan*): cobrir integralmente em `tests/services/test_sync_service.py` fronteira `2026-12-08 23:30 BRT` vs `2026-12-09 00:15 BRT`, virada de ano `Dez/2026 → Jan/2027`, Itaú Azul intocado, reconciliação `prev_cycle_month` + anti-backfill, projeção antecipada dias 9–10 e atraso de `/bills` com idempotência pós-`/bills`, compras gêmeas 1-para-1 e herança após mudança de `external_id`.
