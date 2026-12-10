---
id: 2
type: story
title: "Edição retroativa inline de categoria e status com reflexo no burn-rate"
parent: epic-historico-transacoes
covers: [R5, R6, R7, R8, R9, R10]
after: [1]
refined: true
hitl: false
risk: medium
---

# Edição retroativa inline de categoria e status com reflexo no burn-rate

## Description

Esta story completa o Épico 6 entregando o endpoint autenticado `PATCH /api/transactions/{transaction_id}` e os controles interativos inline nos cards da tela `/transacoes` (criada na Story 1) para reclassificar transações entre as 17 chaves fixas e alternar seu status (`confirmada ↔ ignorada`) em segundos no celular. Ela assegura imutabilidade estrita de `suggested_category`, idempotência em reenvios, tratamento seguro de erros com rollback e redação de segredos, emissão do evento estruturado `transaction_retroactive_edit` (`E06-M1`) e verificação automatizada integrada de reflexo imediato no burn-rate/Telegram e preservação frente a re-syncs do Meu Pluggy (`E06-M2`).

## Requirements

1. **Alteração retroativa inline de categoria entre as 17 chaves fixas** (R6 / E06-FR-05, AD-4)
   **Given** existe uma transação Pluggy já revisada (`confirmada` ou `ignorada`) com `suggested_category` original gravado e Bruno a visualiza em `/transacoes`
   **When** Bruno seleciona outra categoria dentre as 17 chaves exatas de `FALLBACK_LIMITS` no `<select>` do card e aciona `"Salvar categoria"` (ou `"Salvar ignorada"` em item ignorado), enviando `PATCH /api/transactions/{transaction_id}` com `X-API-Key` válida
   **Then** a API atualiza `category_name` e grava novo `reviewed_at` em UTC, **mantém `suggested_category` estritamente imutável**, retorna `200 OK` com `{"status": "success", "changed": true, "item": {...}}` e nunca altera campos estruturais (`description`, `amount_cents`, `date`, `invoice_date`, `card_key`, parcelas)
   **And** na interface web, alterar o `<select>` coloca apenas o card em estado *dirty* (borda `--warning-text`, pill `Alterada`, `<select>` em largura total e barra inline `Salvar categoria` + `Cancelar`), clicar em `Cancelar` restaura o valor salvo sem chamada HTTP, e após o `200 OK` o card atualiza in-place (pill `Salvo` por 3 s + banner verde em `#feedback`) preservando filtros e rolagem — ou sai da lista visível decrementando a contagem com sufixo `"(oculta pelo filtro atual)."` quando não casa mais com o filtro de categoria ativo.

2. **Alternância retroativa inline de status (`confirmada ↔ ignorada`) e restauração segura** (R7 / E06-FR-06, AD-4)
   **Given** existem transações Pluggy revisadas tanto em `confirmada` quanto em `ignorada` (incluindo uma transação ignorada anteriormente sem `category_name` válido salvo no banco)
   **When** Bruno aciona `"Ignorar"` em um card `confirmada` (`{ "review_status": "ignorada" }`) ou `"Restaurar"` / `"Restaurar com esta categoria"` em um card `ignorada` (`{ "review_status": "confirmada", "category_name": "<categoria válida>" }`), ou um cliente envia `PATCH` tentando confirmar um registro cuja categoria final seja nula/inválida
   **Then** a transição `confirmada → ignorada` persiste `review_status = "ignorada"`, atualiza `reviewed_at` em UTC preservando `suggested_category` e transita o card para o visual atenuado/tachado com botão `"Restaurar"` (ou remove-o da lista filtrada com aviso quando o filtro de status estiver em `Confirmadas`)
   **And** a transição `ignorada → confirmada` exige `category_name` final válida dentre as 17 chaves fixas (respondendo `422 Unprocessable Entity` se nula ou inválida), persiste `review_status = "confirmada"` + `category_name` + `reviewed_at` UTC e restaura o visual ativo do card (ou remove-o com aviso quando o filtro estiver em `Ignoradas`)
   **And** durante qualquer `PATCH`, apenas o card em edição fica bloqueado (`savingIds`, `disabled`, rótulo `"Salvando..."`) impedindo duplo clique sem travar a leitura dos demais cards.

3. **Proteção de domínio, idempotência, validação estrita e rollback seguro com redação** (R5, R7 / E06-FR-05, E06-FR-06, E06-FR-08, AD-4, AD-7)
   **Given** um cliente chama `PATCH /api/transactions/{transaction_id}` nos seguintes cenários: (a) `X-API-Key` ausente ou incorreta; (b) `transaction_id < 1`, payload vazio `{}`, campo extra (`amount_cents`, `description`, `suggested_category`, `date`, etc.), categoria fora das 17 chaves ou `review_status="pendente"`; (c) ID inexistente ou registro com `source="webhook"`; (d) transação com `review_status="pendente"`; (e) reenvio idêntico ao estado já persistido (`category_name` e `review_status` inalterados); ou (f) falha `SQLAlchemyError` durante o commit contendo credencial simulada na mensagem de erro
   **When** cada requisição é processada pela API e refletida na interface web
   **Then** a API retorna respectivamente: `403`/`401` em (a); `422 Unprocessable Entity` (`extra="forbid"`) em (b); `404 Not Found` em (c); `409 Conflict` com orientação para a aba `Revisão` em (d); `200 OK` idempotente com `changed: false`, **sem** `commit`, **sem** sobrescrever `reviewed_at` e **sem** emitir log de edição em (e); e `session.rollback()` + `500 Internal Server Error` com mensagem amigável e segredos substituídos por `[REDACTED]` no log (via `redact_secrets` + `extract_url_password`) em (f)
   **And** diante de qualquer erro (`401`/`403`, `404`, `409`, `422`, `500` ou falha de rede), o frontend **reverte imediatamente** o estado visual do card para o último estado persistido confirmado pelo servidor, libera os controles e exibe o banner vermelho específico em `#feedback` (com ação rápida para reautenticar em `401`/`403`).

4. **Telemetria estruturada segura de edição retroativa (`E06-M1`)** (R9 / E06-M1, AD-7)
   **Given** uma edição retroativa efetiva (`changed == True`) conclui o commit no banco (troca de categoria e/ou alternância `confirmada ↔ ignorada`), em contraste com um reenvio idempotente (`changed == False`)
   **When** os logs da aplicação são inspecionados após ambas as chamadas
   **Then** exclusivamente na mutação efetiva (`changed == True`), o sistema registra o evento `INFO` `transaction_retroactive_edit` contendo `tx_id`, `card_key`, `invoice_month`, `old_status`, `new_status`, `category_changed`, `old_category`, `new_category` e `is_projected`
   **And** o log **nunca** contém `description` do estabelecimento, valor monetário individual (`amount_cents`), `X-API-Key` ou qualquer credencial da aplicação (`E06-INV-1`).

5. **Reflexo imediato no burn-rate/Telegram com estornos assinados (`E06-FR-07`, `E06-M2`)** (R8, R10 / E06-FR-07, E06-M2, AD-6)
   **Given** existem no ciclo atual em BRT transações Pluggy revisadas incluindo compras positivas e um estorno negativo (`amount_cents < 0`)
   **When** edições retroativas via `PATCH /api/transactions/{transaction_id}` realizam: (a) troca de categoria de uma compra confirmada, (b) `confirmada → ignorada`, (c) `ignorada → confirmada`, e (d) reclassificação ou descarte/restauração do estorno negativo — seguidas do cálculo de `intel_service.calculate_burn_rate_velocity()` (mesmo motor dos ciclos 07h/22h BRT e de `POST /api/reports/telegram`)
   **Then** cada edição reflete imediatamente no total gasto do ciclo, no gasto por categoria, no saldo restante e na meta diária, preservando integralmente a aritmética em centavos inteiros assinados sem `abs()` (com estorno confirmado abatendo a categoria escolhida e o total, e estorno ignorado deixando de abater)
   **And** edições em transações de faturas passadas (ciclo anterior já encerrado) persistem normalmente no banco sem alterar o burn-rate do ciclo atual.

6. **Preservação integral frente a re-syncs do Meu Pluggy e promoção de parcelas (`E06-FR-07`, `E06-M2`)** (R8, R10 / E06-FR-07, E06-M2, AD-6)
   **Given** uma transação real (`external_id` existente) e uma parcela projetada Santander AA (`is_projected = True`, `projection_key` existente) tiveram sua `category_name` e/ou `review_status` (`confirmada` ou `ignorada`) alterados retroativamente via `PATCH /api/transactions/{transaction_id}`
   **When** novas varreduras do Meu Pluggy (`sync_service._sync_single_card`) executam — tanto re-sync da transação real quanto re-sync com a parcela ainda aberta e posterior promoção in-place quando a parcela real chega no fechamento da fatura
   **Then** a `category_name`, o `review_status`, o `reviewed_at` e o `suggested_category` original de ambos os registros permanecem 100% preservados sem sobrescrita e sem duplicação de parcelas
   **And** toda a suíte `pytest tests/` (incluindo os novos testes em `tests/api/test_transactions.py` e os testes existentes de `/revisao`, `/limites`, `/api/reports/telegram`, `/api/webhooks/transactions`, `sync_service` e `intel_service`) passa sem regressões.

## Boundaries

- Must not change: semântica e proteção `409 Conflict` de `POST /api/reviews/batch` na fila `/revisao` (`E06-INV-5`); ausência de alterações estruturais em `sync_service.py` e `intel_service.py` (`AD-6`); schema Alembic `9b7d2e4c1a80` sem novas migrações (`AD-5`); imutabilidade absoluta de `suggested_category` (`E06-INV-3`); exclusividade das 17 chaves de `FALLBACK_LIMITS` e dos cartões `santander_aa` e `itau_azul`; ausência de totalizador monetário agregado em `/transacoes` (`E06-OQ-2`).
- Fora desta story: edição de descrição, valor, data da compra, fatura, cartão ou parcelas; exclusão física de transações; propagação automática de edição retroativa para parcelas futuras já projetadas (cada parcela já criada preserva sua própria decisão revisada conforme auditoria de `AD-6`); visão dupla de fatura nos dias 9 e 10 (`E07` / `E06-OQ-1`).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-historico-transacoes/epic-historico-transacoes.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md, section Requirements (E06-FR-05..08), Rules, edge cases and failure modes and Instrumentation (E06-M1, E06-M2)
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/ux-epic-historico-transacoes.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/DESIGN.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#key-flows
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#state-patterns
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#voice-and-tone
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#accessibility-floor
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-historico-transacoes/arch-epic-historico-transacoes.md, section Story seam contracts, Component and state flows, Invariants and decisions (AD-4, AD-6, AD-7) and Security, telemetry and verification plan

## Notes

- Decision herdada do épico (2026-12-07): depende da Story 1 (`after: [1]`) pois reutiliza a tela `/transacoes`, o router `src/app/api/transactions.py` e os schemas base introduzidos na Story 1.
- Nota de pós-merge (`arch-epic-historico-transacoes.md`, seção *Spine impact and deferred*): após concluir `E06-S1` e `E06-S2`, manter `AGENTS.md` coerente quando atualizado (rotas `/transacoes`, `GET /api/transactions`, `PATCH /api/transactions/{transaction_id}`).
