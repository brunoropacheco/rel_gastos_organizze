---
title: 'Motor de burn-rate com gate de revisão, abatimento de estornos e cadência 07h/22h'
type: feature
ticket: 3
created: '2026-12-04'
status: built
baseline_revision: '43c92f90ff54b94525dc2b9ae216deb7864b9867'
route: oneshot
route_source: pinned
risk: medium
review: none
review_source: pinned
lenses_ran: []
review_loop_iteration: 0
context:
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/tickets/epic-migracao-meu-pluggy/tickets/story-motor-de-burn-rate-com-gate-de-revisao-abatimento-de-estorno.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** O motor de burn-rate atual soma qualquer transação do mês (incluindo `pendente`, `ignorada` e `webhook`), aplica `abs()` quebrando estornos negativos, calcula a data de referência em UTC (virando prematuramente a fatura às 22h BRT do dia 10), enche a barra de categoria no Telegram em saldo líquido negativo e agenda o cron nos horários antigos (07h, 21h e 10:22 BRT).

**Approach:** Atualizar `intel_service.py` para filtrar exclusivamente transações `pluggy`/`pluggy_projected` com `review_status='confirmada'` no ciclo dia 10 em BRT (`UTC-3`), usar aritmética assinada sem `abs()` e emitir o log estruturado `cycle_reconciliation`; corrigir a barra de categoria em `notify_service.py` para `max(0.0, c_spent / c_limit)`; tornar `run_cron.py` resiliente a falhas do Pluggy emitindo `pluggy_sync_summary ... telegram=<ok|error>`; e ajustar o `Dockerfile` exclusivamente para 07:00 (`0 10 * * *`) e 22:00 BRT (`0 1 * * *`), preservando `env >> /etc/environment` em `entrypoint.sh`.

</frozen-after-approval>

## Implementation Notes

Rota `oneshot` escolhida pelo usuário dando continuidade após validação local das Stories 5.1 e 5.2.

- **Motor de burn-rate e conferência (`src/app/services/intel_service.py`):** Adicionada `get_brt_today()` em `BRT = UTC-3` como data de referência padrão do fechamento dia 10 (evitando virada prematura às 22h BRT / 01h UTC). `get_current_month_spent` agora filtra `source IN ('pluggy', 'pluggy_projected')` e `review_status == 'confirmada'` no ciclo vigente, soma centavos assinados sem `abs()` (abatendo estornos negativos no total e por categoria) e registra o log estruturado `cycle_reconciliation` por cartão e pendentes sem expor pendências no Telegram.
- **Telegram (`src/app/services/notify_service.py`):** Corrigida a barra de progresso de categoria de `abs(c_spent) / c_limit` para `max(0.0, c_spent / c_limit)` (renderizando `0%` quando líquido negativo) mantendo o relatório limpo sem avisos de pendências.
- **Rotina agendada e cron (`src/scripts/run_cron.py`, `src/app/services/sync_service.py`, `Dockerfile`):** `run_sync_and_reconcile` recebeu `emit_summary_log: bool = True` para que `run_cron.py` emita uma única linha final `pluggy_sync_summary ... telegram=<ok|error>` no fechamento do ciclo. Em falha de sync Pluggy, `run_cron.py` preserva o banco e prossegue com o envio Telegram sobre o último estado confirmado; em falha do Telegram, preserva dados sincronizados sem vazar `CALLMEBOT_USER`. `Dockerfile` agendado exclusivamente às 07:00 BRT (`0 10 * * *`) e 22:00 BRT (`0 1 * * *`), removendo 21:00 e 10:22 BRT e mantendo `entrypoint.sh` (`env >> /etc/environment`) intacto.
- **Verificação:** Reescrito `tests/services/test_intel_service.py`, expandido `tests/services/test_notify_service.py` e adicionado `tests/scripts/test_run_cron.py` — suíte completa `pytest tests/` 100% verde (55 passed).

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `WEBHOOK_API_KEY=test CALLMEBOT_USER=test PLUGGY_CLIENT_ID=test-cid PLUGGY_CLIENT_SECRET=test-secret PLUGGY_ITEM_ID_SANTANDER=item-santander PLUGGY_ITEM_ID_ITAU=item-itau .venv/bin/python -m pytest tests/ -v` -- expected: 55 passed, 0 failed.
