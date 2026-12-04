---
title: 'Ingestão Pluggy por banco, corte do Organizze e parcelas automáticas'
type: feature
ticket: 1
created: '2026-12-04'
status: built
baseline_revision: 'd61c9ede2d253981695405ff1c8687ccfb10d3e6'
route: oneshot
route_source: pinned
risk: high
review: none
review_source: pinned
lenses_ran: []
review_loop_iteration: 0
context:
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/tickets/epic-migracao-meu-pluggy/tickets/story-ingestao-pluggy-por-banco-corte-do-organizze-e-parcelas-auto.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A sincronização atual depende da API descontinuada do Organizze (`token_organizze`, `src/app/services/organizze.py`), não suporta estornos negativos (`amount_cents >= 0`) nem o ciclo de revisão/projeção assimétrica exigido para Santander AA e Itaú Azul via Meu Pluggy.

**Approach:** Substituir integralmente o Organizze pela API pessoal do Meu Pluggy (`pluggy_client.py`, `pluggy_categories.py` e novo `sync_service.py`) com corte limpo da tabela `transactions` via Alembic preservando `Limits`, aplicando recorte do ciclo atual (dia 10 em BRT) e faturas futuras, descarte de pagamentos/fantasmas, centavos assinados, projeção/promoção in-place de parcelas somente no Santander AA, alocação por `billForecastDate` no Itaú Azul, de-para estático puro para as 17 categorias fixas, imutabilidade pós-revisão, rollback isolado por cartão com sanitização de segredos e log estruturado `pluggy_sync_summary`.

</frozen-after-approval>

## Implementation Notes

Rota `oneshot` escolhida a pedido do usuário (opção mais rápida) com especificação completa já detalhada na story 5.1 e em `arch-epic-migracao-meu-pluggy.md`.

- **Config e segurança:** `src/app/core/config.py` agora exige `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID_SANTANDER`, `PLUGGY_ITEM_ID_ITAU` (com opcionais `PLUGGY_ACCOUNT_ID_*` e `PLUGGY_API_BASE_URL`) e remove `TOKEN_ORGANIZZE`. `.gitignore` passou a ignorar `*.xls`/`*.xlsx` para manter a planilha local fora do Git.
- **Schema e migração:** `src/app/models/transaction.py` removeu `ge=0` de `amount_cents` e adicionou as 8 colunas e índice composto `(review_status, invoice_date)`. A revisão Alembic `9b7d2e4c1a80` (`alembic/versions/9b7d2e4c1a80_pluggy_cutover_schema.py`) faz `DELETE FROM transactions` preservando `limits`, cria colunas/índices e suporta downgrade limpo. `alembic/env.py` recebeu `disable_existing_loggers=False` para não silenciar loggers da aplicação quando rodado em processo.
- **Cliente, de-para e sync:** Criados `src/app/services/pluggy_categories.py` (constantes de domínio + de-para estático puro para as 17 chaves de `FALLBACK_LIMITS`), `src/app/services/pluggy_client.py` (auth, paginação por cursor com teto de 50 páginas e guarda de cursor repetido, máx. 2 retries em 429/5xx/rede, zero retry em 401/403 e redação de segredos) e reescrito `src/app/services/sync_service.py` (recorte dia 10 BRT, descarte de pagamentos/fantasmas, projeção/promoção in-place Santander AA, alocação `billForecastDate` Itaú Azul, imutabilidade pós-revisão, rollback isolado por cartão e telemetria `pluggy_sync_summary`).
- **Correção durante testes:** O fallback de `_find_previous_confirmed_installment` passou a restringir-se a registros sem `external_id` e com valor compatível, impedindo que uma compra não confirmada no mesmo estabelecimento herdasse indevidamente a confirmação de outra compra distinta.
- **Limpeza legado:** Removidos `src/app/services/organizze.py`, `src/app/schemas/organizze.py`, `tests/services/test_organizze.py`, `test_organizze_api.py`, `scripts/spike_pluggy.py` e `scripts/pluggy_proxima_fatura.py`.
- **Observação sobre suíte pré-existente:** Adicionado `aiosqlite` em `pyproject.toml` (`[project.optional-dependencies].dev`). Os 6 testes legados de `tests/services/test_intel_service.py` (desatualizados antes desta story, como previsto em `arch-epic-migracao-meu-pluggy.md`) permanecem intocados para a Story 5.3; os demais 38 testes passaram integralmente.

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `WEBHOOK_API_KEY=test CALLMEBOT_USER=test PLUGGY_CLIENT_ID=test-cid PLUGGY_CLIENT_SECRET=test-secret PLUGGY_ITEM_ID_SANTANDER=item-santander PLUGGY_ITEM_ID_ITAU=item-itau .venv/bin/python -m pytest tests/ --ignore=tests/services/test_intel_service.py -v` -- expected: 38 passed, 0 failed.
