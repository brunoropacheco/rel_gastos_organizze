---
type: epic
title: "Migração Organizze para Meu Pluggy"
parent: initiative-rel-gastos-organizze
covers: [R17]
sources:
  - _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/ux-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/mockups/key-revisao-e-limites.html
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md
after: []
refined: true
risk: high
---

# Migração Organizze para Meu Pluggy

## Description

Substitui integralmente a integração descontinuada da API v2 do Organizze pela API pessoal do Meu Pluggy para os cartões Santander AA (final `7444`) e Itaú Azul (final `0185`), cobrindo fatura atual e futuras com corte limpo de dados legados, regras específicas de parcelas por banco, página web mobile-first unificada (`Revisão` e `Limites`), abatimento real de estornos e cadência 2x/dia (07h e 22h BRT) no Telegram.

## Outcome

Bruno acompanha o orçamento mensal dos cartões Santander AA e Itaú Azul via Meu Pluggy com precisão de fatura ≤ R$ 1,00 (meta excelente R$ 0,00, `E05-KR-1`), confiabilidade ≥ 98% nos 14 ciclos semanais 07h/22h BRT (`E05-KR-2`) e ≥ 70% de acerto inicial no de-para estático (`E05-KR-3`), revisando lançamentos pendentes no celular em menos de 2 minutos.

## Requirements

- R1 (E05-FR-01, E05-FR-02, E05-FR-03): Sincronizar faturas e transações exclusivamente via API do Meu Pluggy (`/bills` e `/v2/transactions` com cursor) para Santander AA (final `7444`) e Itaú Azul (final `0185`) na fatura atual e futuras (usando a última fatura fechada do Santander apenas em memória para projeção), removendo completamente a integração Organizze e descartando pagamentos de fatura e registros fantasmas (`0001`).
- R2 (E05-FR-04, E05-FR-05): Normalizar compras (`+`) e estornos reais (`-`) em centavos inteiros assinados e aplicar regras de parcelas por banco: no Santander AA, projetar parcelas recorrentes `N+1/T` faltantes em `PENDING` herdando categoria/status da anterior e promover in-place no fechamento sem duplicar; no Itaú Azul, alocar por `billForecastDate` sem projeção artificial e sem somar meses futuros no ciclo atual.
- R3 (E05-FR-06, E05-FR-07): Mapear estaticamente a categoria Pluggy para uma das 17 categorias fixas (fallback `outros`, sem regras por estabelecimento ou aprendizado) e manter ciclo de vida com status inicial `pendente`, deduplicação por `external_id` e imutabilidade pós-revisão (`confirmada` / `ignorada`).
- R4 (E05-FR-12): Tratar falhas de autenticação, expiração de consentimento, timeout ou indisponibilidade do Meu Pluggy com rollback por cartão, logs sanitizados sem credenciais e preservação integral do estado no PostgreSQL.
- R5 (E05-M1): Registrar log estruturado por ciclo (`pluggy_sync_summary`) com status, cartões processados, contagens operacionais (pendentes, projetadas, reconciliadas, descartadas) e status do envio Telegram, sem valores individuais nem credenciais, para verificar `E05-KR-2`.
- R6 (E05-FR-09): Entregar página web mobile-first unificada (`Revisão` e `Limites` sem referências ao Organizze, com `/` redirecionando para `/revisao`) exibindo a fila de transações `pendentes` da fatura atual e futuras (data, cartão, descrição, parcela, valor com destaque verde para estornos e categoria sugerida) para confirmar, trocar entre as 17 categorias ou ignorar em lote (`Salvar tudo`) de forma atômica e idempotente.
- R7 (E05-FR-10): Proteger tanto a leitura da fila (`GET /api/reviews/pending`) quanto as mutações em lote (`POST /api/reviews/batch`) com `X-API-Key` (compartilhando opção `"Lembrar neste aparelho"` em `localStorage` com `/limites`) e preservar as escolhas na tela em caso de erro `401`/`403`.
- R8 (E05-M2): Persistir de forma imutável `suggested_category` junto à `category_name` final e `reviewed_at` para permitir apuração direta da taxa de acerto do de-para inicial (`E05-KR-3`) após 7 dias.
- R9 (E05-FR-08): Calcular o burn-rate do ciclo dia 10 (em BRT `UTC-3`) somando exclusivamente transações Pluggy/projetadas `confirmadas` em centavos assinados sem `abs()` (abatendo estornos na categoria e no total, com barra de progresso da categoria em `0%` quando líquido negativo) e isolando registros `webhook`.
- R10 (E05-FR-11): Executar varredura Pluggy, cálculo de burn-rate e envio do relatório Telegram limpo (sem avisos de pendências) exclusivamente às 07:00 e 22:00 BRT (removendo 21:00 e 10:22 BRT), prosseguindo com o envio a partir do último estado confirmado caso o Pluggy falhe.
- R11 (E05-M3): Registrar log de conferência por cartão no ciclo atual (`cycle_reconciliation` com confirmados/projetados do Santander AA, confirmados do Itaú Azul e pendentes apenas em log, nunca no Telegram) para verificar `E05-KR-1`.

## Constraints

- `E05-INV-1` (Sigilo de credenciais): Nenhuma credencial Pluggy, PostgreSQL, CallMeBot ou API Key aparece em código, logs, respostas HTTP ou repositório (`AD-7`).
- `E05-INV-2` (Aritmética em centavos assinados): Todo valor monetário é persistido e somado em inteiros assinados (`int`), sem floats e sem `abs()` no cálculo de burn-rate ou na barra de progresso de categoria (`AD-5`).
- `E05-INV-3` (Gate de revisão): Nenhuma transação nova do Pluggy entra no cálculo do burn-rate/Telegram antes de confirmada pelo Bruno (exceto parcelas projetadas que herdam confirmação da parcela anterior) (`AD-2`, `AD-3`).
- `E05-INV-4` (Imutabilidade pós-revisão): Varreduras subsequentes nunca sobrescrevem `category_name`, `suggested_category`, `review_status` ou `reviewed_at` de transações já `confirmadas` ou `ignoradas`; mutações conflitantes retornam `409 Conflict` (`AD-2`, `AD-6`).
- `E05-INV-5` (Escopo exclusivo): Apenas Santander AA (`santander_aa`) e Itaú Azul (`itau_azul`) entram no pipeline e todas as categorias confirmadas pertencem às 17 chaves exatas de `FALLBACK_LIMITS` (`AD-4`).
- Corte limpo de dados e código (`AD-1`, `AD-4`): Migração Alembic executa `DELETE FROM transactions` mantendo `Limits` intacta; de-para estático puro sem heurísticas por estabelecimento nem aprendizado; módulos Organizze e scripts de spike removidos em `E05-S1`.

## Done when

- **Precisão da fatura (`E05-KR-1`):** Soma de confirmados + projetados no log `cycle_reconciliation` bate com os apps Santander AA e Itaú Azul dentro da banda Bom (≤ R$ 1,00; Excelente R$ 0,00) após 1 semana.
- **Confiabilidade 2x/dia (`E05-KR-2`):** Logs `pluggy_sync_summary` comprovam ≥ 98% dos ciclos concluídos (meta excelente 14/14 na semana às 07h e 22h BRT).
- **Acerto do de-para (`E05-KR-3`):** Consulta sobre `suggested_category` vs. `category_name` em transações confirmadas não projetadas atinge ≥ 70% sem troca (banda Passável ≥ 50%) após 1 semana.
- Integração Organizze e scripts de spike removidos do repositório; página web mobile-first `/revisao` + `/limites` ativa sem menções ao Organizze e protegida por `X-API-Key`; suíte `pytest tests/` verde cobrindo ingestão, projeção/promoção, revisão em lote, burn-rate assinado em BRT e resiliência.

## Boundaries

- Fora de escopo: reativação da captura/conciliação Apple Wallet (`E05-OQ-1`), carga retroativa de faturas passadas (Pluggy ou `.xls`), aprendizado automático/regras por estabelecimento, filtros ou histórico na página web, avisos de pendências no Telegram, conta corrente/débito/PIX e multiusuário.
- Must not change: tabela de limites (`Limits`) e contrato de `GET/PUT /api/limits`; 17 chaves exatas de `FALLBACK_LIMITS`; preservação da exportação de variáveis de ambiente para o cron no script de entrada do container; rota `/api/webhooks/transactions` sem remoção destrutiva (apenas isolada do cálculo Pluggy).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md, section Requirements
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
- prototype — _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/ux-epic-migracao-meu-pluggy.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/DESIGN.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/mockups/key-revisao-e-limites.html
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md

## Notes

- Decision: 2026-12-04 — Resolvido `Source conflict` em `R6`/`R7` (`E05-FR-09`, `E05-FR-10`): `AD-6` (`arch-epic-migracao-meu-pluggy.md`) prevalece — `X-API-Key` obrigatória tanto na leitura (`GET /api/reviews/pending`, zero transações no SSR, tela de desbloqueio sem chave em `localStorage`) quanto nas mutações (`POST /api/reviews/batch`). Alinhamento aplicado também em `EXPERIENCE.md`.
- Decision: 2026-12-04 — Sequenciamento confirmado em ordem `1 → 2 → 3`: Story 2 depende de Story 1 (schema/fila pendente) e Story 3 espera Story 1 e Story 2 como trava de segurança de release para não subir o filtro `confirmada`-only em produção antes de `/revisao` existir.
- Decision: 2026-12-04 — Riscos aprovados pelo Bruno: Épico 5 (`high`), Story 1 (`high`), Story 2 (`medium`) e Story 3 (`medium`).
- High-risk check: após 7 dias em produção, conferência manual do log `cycle_reconciliation` contra os apps Santander AA e Itaú Azul (`E05-KR-1`) + auditoria dos logs do Railway confirmando zero credenciais expostas e remoção efetiva de `TOKEN_ORGANIZZE`.
- Handoff `R5` (`E05-M1` / `pluggy_sync_summary`): Story 1 produz e retorna as contagens estruturadas da varredura Pluggy (`status`, `cards`, `inserted_pending`, `projected_*`, `reconciled`, `skipped_*`); Story 3 acopla `telegram=<ok|error>` no fechamento do ciclo em `run_cron.py`.
- Open question: `E05-ARCH-OQ-1` (Bruno, antes do deploy de produção) — configurar `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID_SANTANDER`, `PLUGGY_ITEM_ID_ITAU` (e opcionais `PLUGGY_ACCOUNT_ID_*`) no Railway e remover `TOKEN_ORGANIZZE` antes do primeiro boot após o merge (`hitl` coberto na story 1).
- Open question: `E05-OQ-3` / `E05-ARCH-OQ-2` (Bruno, antes do commit de código) — manter `movimentacoes_bruno_20240201_20261231.xls` fora do Git (via `.gitignore` ou remoção local).
- Parked: Reativação Apple Wallet + Pluggy (`E05-OQ-1`) e alerta Telegram de consentimento Open Finance expirado (`E05-OQ-2`) ficam para épico futuro.
