---
type: epic
title: "Consulta e Edição Retroativa de Transações"
parent: initiative-rel-gastos-organizze
covers: [R18]
sources:
  - _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/ux-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-historico-transacoes/arch-epic-historico-transacoes.md
after: [epic-migracao-meu-pluggy]
status: done
refined: true
risk: medium
---

# Consulta e Edição Retroativa de Transações

## Description

Evolui o shell web mobile-first do Co-Piloto Financeiro para 3 abas (`Revisão` | `Transações` | `Limites`) e entrega a nova tela `/transacoes` respaldada por endpoints autenticados dedicados (`GET /api/transactions` e `PATCH /api/transactions/{transaction_id}`), permitindo ao Bruno consultar lançamentos Pluggy já revisados (`confirmada` e `ignorada`) dos cartões Santander AA e Itaú Azul com filtros combináveis e corrigir retroativamente a categoria (17 chaves fixas) ou o status (`confirmada ↔ ignorada`) sem recorrer a SQL manual no PostgreSQL, preservando integralmente `suggested_category`, a proteção frente a re-syncs do Meu Pluggy e o reflexo imediato no burn-rate/Telegram.

## Outcome

Bruno localiza e corrige retroativamente qualquer lançamento revisado dos cartões Santander AA e Itaú Azul no celular em ≤ 20 s (`E06-KR-1`, meta excelente ≤ 10 s), com 100% de preservação das decisões frente aos re-syncs do Meu Pluggy, `suggested_category` intacto e reflexo exato no burn-rate/Telegram (`E06-KR-2`), eliminando intervenções manuais em SQL em ≥ 95% das correções (`E06-KR-3`, meta excelente 100%).

## Requirements

- R1 (E06-FR-01): Evoluir a barra superior compartilhada para 3 abas (`Revisão` | `Transações` | `Limites`) com ergonomia mobile-first (`360px`–`430px`) e expor `GET /transacoes` sem nenhum dado financeiro embutido no HTML SSR, preservando `/revisao` dedicada exclusivamente à fila `pendente`.
- R2 (E06-FR-02): Listar via `GET /api/transactions` e exibir em `/transacoes` exclusivamente transações Pluggy (`pluggy`, `pluggy_projected`) dos cartões `santander_aa` e `itau_azul` com `review_status` `confirmada` ou `ignorada` (excluindo `pendente` e isolando `source="webhook"`), ordenadas por `date DESC, id DESC`, apresentando data, fatura (`YYYY-MM`), cartão, descrição completa, indicador de parcela/projetada, valor assinado em BRL com destaque de estornos, categoria atual e status revisado.
- R3 (E06-FR-03): Permitir combinação livre em lógica `AND` dos filtros obrigatórios — busca textual case-insensitive por nome/descrição, categoria (17 chaves fixas), fatura (`YYYY-MM` populada dinamicamente do banco com seleção padrão inteligente para o ciclo atual BRT ou fatura mais recente com revisadas + `Todas as faturas`) e cartão (`Santander AA` / `Itaú Azul`) — com ação `Limpar filtros` e paginação controlada (`limit`/`offset` + `Carregar mais transações`), sem totalizador monetário agregado.
- R4 (E06-FR-04): Exibir por padrão ambos os status revisados (`Todas revisadas`: `confirmada` + `ignorada`) com diferenciação visual inequívoca para itens `ignorada` (valor tachado/atenuado, badge `Ignorada`, controles nítidos e fallback de categoria quando aplicável) e oferecer filtro explícito de status revisado (`Todas revisadas` | `Confirmadas` | `Ignoradas`) rejeitando `pendente`.
- R5 (E06-FR-08): Proteger leitura (`GET /api/transactions`) e edição retroativa (`PATCH /api/transactions/{transaction_id}`) com `verify_webhook_api_key` (`X-API-Key` compartilhada via `localStorage` `copiloto_api_key`), retornar erros determinísticos (`401`/`403`, `404`, `409`, `422`, `500` com rollback atômico) e sanitizar logs/respostas sem jamais expor credenciais ou dados financeiros individuais.
- R6 (E06-FR-05): Permitir alteração retroativa inline da `category_name` de qualquer transação Pluggy já revisada em `/transacoes` para qualquer uma das 17 chaves fixas de `FALLBACK_LIMITS` via `PATCH /api/transactions/{transaction_id}`, atualizando `reviewed_at` em UTC, preservando `suggested_category` estritamente imutável e rejeitando alteração de campos estruturais ou exclusão física (`422` com `extra="forbid"`).
- R7 (E06-FR-06): Permitir alternância retroativa inline de `review_status` (`confirmada ↔ ignorada`) via `PATCH /api/transactions/{transaction_id}` — retirando itens ignorados do orçamento, exigindo categoria válida dentre as 17 chaves ao restaurar para `confirmada`, suportando edição de categoria em item `ignorada`, rejeitando alvo `pendente` (`409`) e `webhook`/inexistente (`404`), travando cliques duplicados por card com reversão visual em falha e tratando reenvios idênticos de forma idempotente sem sobrescrever `reviewed_at`.
- R8 (E06-FR-07): Garantir que toda edição retroativa em transações do ciclo atual reflita imediatamente no próximo cálculo de burn-rate (`intel_service`, ciclos 07h/22h BRT e `POST /api/reports/telegram`) em centavos inteiros assinados sem `abs()` (inclusive estornos negativos) e que varreduras futuras do Meu Pluggy (horárias `:30`, ciclos 07h/22h e promoção in-place de parcelas projetadas Santander AA) nunca sobrescrevam a categoria ou o status revisados manualmente.
- R9 (E06-M1): Registrar log estruturado seguro `transaction_retroactive_edit` exclusivamente em mutações efetivas (`changed == True`) contendo apenas metadados estruturais (`tx_id`, `card_key`, `invoice_month`, `old_status`, `new_status`, `category_changed`, `old_category`, `new_category`, `is_projected`) — sem descrição, valor individual ou credenciais — para auditar `E06-KR-1` e `E06-KR-3`.
- R10 (E06-M2): Provar por trilha persistida (`reviewed_at`, `suggested_category`, `category_name`, `review_status`) e testes integrados a integridade 100% pós-edição frente aos re-syncs do Meu Pluggy e o reflexo exato no burn-rate/Telegram (`E06-KR-2`).

## Constraints

- `E06-INV-1` (Sigilo de credenciais e SSR sem dados financeiros): Nenhuma credencial em código, logs ou respostas HTTP; HTML SSR de `/transacoes` não contém transações nem faturas; `X-API-Key` obrigatória em leitura e escrita (`AD-2`, `AD-7`).
- `E06-INV-2` (Aritmética em centavos inteiros assinados): Todo valor permanece inteiro assinado (`amount_cents`), sem floats e sem `abs()`, abatendo estornos (`< 0`) quando `confirmada` (`AD-4`, `AD-6`).
- `E06-INV-3` (Imutabilidade de `suggested_category`): Nenhuma edição retroativa altera `suggested_category`, preservando a métrica de acurácia do de-para (`E05-KR-3` / `E05-M2`) (`AD-4`).
- `E06-INV-4` (Imutabilidade frente ao sync automático do Pluggy): Re-syncs horários/diários e promoção in-place de parcelas projetadas Santander nunca sobrescrevem `category_name` ou `review_status` de itens `confirmada` ou `ignorada`; apenas `PATCH /api/transactions/{transaction_id}` realiza mutação manual atualizando `reviewed_at` em UTC (`AD-4`, `AD-6`).
- `E06-INV-5` (Isolamento de escopo e preservação da fila `/revisao`): Apenas `PLUGGY_SOURCES` (`pluggy`, `pluggy_projected`) dos cartões `santander_aa` e `itau_azul` já revisadas entram em `/transacoes`; `source="webhook"` permanece isolado; categorias restritas às 17 chaves de `FALLBACK_LIMITS`; `POST /api/reviews/batch` mantém intacta sua rejeição `409 Conflict` (`AD-1`, `AD-3`).
- Zero migração Alembic e portabilidade SQL (`AD-5`): Reutilizar integralmente o schema `9b7d2e4c1a80` e seus índices com queries SQLAlchemy portáteis (PostgreSQL + SQLite em memória) e `Session` síncrono (`AD-1`, `AD-5`).
- Contratos arquiteturais vinculantes `AD-1` a `AD-7`: Router dedicado `transactions.py` + extensão não-destrutiva de `schemas/transaction.py` (`AD-1`), shell 3 abas zero-CDN sem `.sticky-footer` (`AD-2`), padrão inteligente de fatura BRT + filtros `AND` + paginação `limit=50`/`offset` (`AD-3`), `PATCH` restrito com `extra="forbid"` e idempotência (`AD-4`), zero migração Alembic (`AD-5`), compatibilidade verificada sem alterar `sync_service.py`/`intel_service.py` (`AD-6`), auth `X-API-Key` + rollback + `redact_secrets` + log seguro (`AD-7`).

## Done when

- **Agilidade no celular (`E06-KR-1`):** Fluxo completo de filtrar e corrigir categoria ou alternar `confirmada ↔ ignorada` em `/transacoes` executa inline sem modal, mantendo filtros e rolagem, dentro da banda Bom (≤ 20 s; Excelente ≤ 10 s) em 2 semanas de uso.
- **Integridade pós-edição e re-sync (`E06-KR-2`):** 100% das transações editadas retroativamente preservam categoria, status e `suggested_category` após ciclos horários (`:30`) e diários (`07h/22h BRT`) do Meu Pluggy e refletem exatamente no burn-rate/Telegram (`E06-M2`).
- **Independência de SQL manual (`E06-KR-3`):** Eventos `transaction_retroactive_edit` (`E06-M1`) comprovam ≥ 95% das correções realizadas via `/transacoes` nas 2 primeiras semanas (meta excelente 100%).
- Suíte `pytest tests/` integralmente verde cobrindo SSR 3 abas sem dados financeiros, auth, filtros combináveis, padrão inteligente BRT, paginação, `PATCH` retroativo (incluindo `401`/`403`/`404`/`409`/`422`/`500`, rollback e `redact_secrets`), idempotência, log seguro `transaction_retroactive_edit`, integração com `intel_service` (inclusive estornos negativos) e preservação no re-sync/promoção de parcelas em `sync_service`, sem regressões em `/revisao`, `/limites`, `/api/reports/telegram` e `/api/webhooks/transactions`.

## Boundaries

- Fora de escopo deste épico: **E07 — Visão dupla de fatura nos dias 9 e 10** (`E06-OQ-1`, estacionado como próximo épico imediato), totalizador monetário agregado em `/transacoes` (`E06-OQ-2` — barra de resultados exibe apenas contagem de lançamentos), exportação CSV/Excel ou gráficos, edição de campos estruturais (`description`, `amount_cents`, `date`, `invoice_date`, `card_key`, parcelas) ou exclusão física, carga retroativa de faturas ausentes no PostgreSQL, exibição/edição de transações `pendente` ou registros `source="webhook"`, conta corrente/débito/PIX e multiusuário.
- Must not change: comportamento e contrato de `/revisao`, `GET /api/reviews/pending`, `POST /api/reviews/batch` (`409 Conflict` preservado), `/limites`, `GET/PUT /api/limits`, `POST /api/reports/telegram`, `POST /api/webhooks/transactions` (`TransactionCreate`/`TransactionResponse`), schema Alembic `9b7d2e4c1a80`, lógica de `sync_service.py` e `intel_service.py`, e o conjunto exato das 17 chaves de `FALLBACK_LIMITS`.

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md, section Requirements (R18)
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/ux-epic-historico-transacoes.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/DESIGN.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-historico-transacoes/arch-epic-historico-transacoes.md

## Notes

- Waits on epic-migracao-meu-pluggy because: depende do schema Pluggy (`9b7d2e4c1a80`), shell mobile-first compartilhado (`/revisao`, `/limites`), autenticação `X-API-Key`, imutabilidade pós-revisão no `sync_service` e cálculo assinado de burn-rate em BRT entregues no Épico 5 (já concluído).
- Decision: 2026-12-07 — Fatiamento adotado verbatim do `Chunky story slice map` de `prd-epic-historico-transacoes.md` em 2 stories verticais sequenciais (`6.1 → 6.2`), ambas detalhadas e prontas para execução (`refined: true`), com risco `medium` no épico e nas duas stories.
- Decision: 2026-12-07 — Paginação simples `limit=50` (máx. `200`) + `offset=0` com `total_count` e `has_more` adotada via `AD-3` (fechando `E06-OQ-3`); totalizador monetário agregado (`E06-OQ-2`) mantido explicitamente fora da API e da UI.
- Parked: **E07 — Visão dupla de fatura nos dias 9 e 10** (`E06-OQ-1`: cartão vira dia 11, mas na prática compras a partir do dia 9 entram na fatura seguinte; exibir visão conjunta da fatura atual e seguinte nos dias 9 e 10) estacionado para execução imediatamente após o Épico 6.
