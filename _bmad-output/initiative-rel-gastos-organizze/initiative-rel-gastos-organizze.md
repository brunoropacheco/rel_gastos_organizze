---
type: initiative
title: "Co-Piloto Financeiro Organizze (rel_gastos_organizze)"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/product-brief/product-brief.md
  - _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/ux-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/ux-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-historico-transacoes/arch-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-virada-ciclo-e-resiliencia-pluggy/arch-epic-virada-ciclo-e-resiliencia-pluggy.md
after: []
status: in-progress
risk: high
---

# Co-Piloto Financeiro Organizze (rel_gastos_organizze)

## Description

Sistema de inteligência financeira pessoal em PostgreSQL que monitora faturas dos cartões Santander AA e Itaú Azul, calcula burn-rate mensal com projeção de fechamento e envia alertas via Telegram (CallMeBot), agora evoluindo no Épico 5 para substituir a API descontinuada do Organizze pela API pessoal do Meu Pluggy com varredura horária silenciosa (`:30`), ciclos completos com Telegram 2x/dia (07h e 22h BRT), revisão mobile-first e disparo sob demanda do relatório no Telegram.

## Outcome

O usuário (Bruno) obtém visibilidade diária e preditiva sobre seus gastos de cartão de crédito sem duplicidades, com faturas sincronizadas de hora em hora via Meu Pluggy (minuto `:30` silencioso) e relatórios completos no Telegram às 07h e 22h BRT (ou sob demanda pela página `/revisao`), estornos abatidos e revisão rápida de categorias no celular.

## Requirements

- R1 (FR-01): O sistema deve expor um endpoint Webhook para receber dados de gastos do iOS *(estacionado no E05; registros `webhook` isolados do burn-rate até reintegração futura)*.
- R2 (FR-02): O sistema deve sincronizar periodicamente com a API Organizze (v2) para validar gastos manuais ou futuras parcelas *(substituído integralmente pelo Meu Pluggy em R17 / E05)*.
- R3 (FR-03): O sistema deve ler notificações da Apple Wallet via automação de "Atalhos" do iOS *(estacionado no E05)*.
- R4 (FR-04): Conciliação Automática: identificar e mesclar gastos capturados via Webhook com os que aparecerem posteriormente na API do Organizze *(estacionada para Apple Wallet no E05; substituída pela deduplicação Pluggy e projeção/reconciliação em R17 / E05)*.
- R5 (FR-05): Calcular o Burn-Rate Velocity (Média de gastos diários vs. Dias restantes).
- R6 (FR-06): Projetar o saldo final de mês considerando gastos fixos e parcelas projetadas.
- R7 (FR-07): Gerar o Gráfico Burn-down Textual para envio via Telegram.
- R8 (FR-08): Armazenar todas as transações em um banco de dados PostgreSQL.
- R9 (FR-09): O sistema deve ler os limites de categoria diretamente de uma tabela de configuração no PostgreSQL.
- R10 (NFR-01): O servidor Python deve estar disponível 24/7 rodando em Docker/Railway.
- R11 (NFR-02): Toda comunicação (Webhook, APIs) deve obrigatoriamente utilizar HTTPS/TLS 1.2+.
- R12 (NFR-03): Endpoints protegidos devem exigir um Token de Autenticação (API Key) no Header.
- R13 (NFR-04): O banco de dados PostgreSQL deve utilizar conexões SSL obrigatórias.
- R14 (NFR-05): Uso estrito de variáveis de ambiente para tokens (Meu Pluggy, Postgres, CallMeBot, API Key); credenciais nunca devem aparecer em logs.
- R15 (NFR-06): O sistema deve anonimizar ou omitir valores sensíveis em logs de depuração.
- R16 (NFR-07): O banco de dados deve possuir rotina de backup automático para evitar perda de dados históricos.
- R17 (E05 / prd-epic-migracao-meu-pluggy): Substituir integralmente a sincronização descontinuada do Organizze pela API pessoal do Meu Pluggy para Santander AA e Itaú Azul (fatura atual e futuras, com varredura horária silenciosa no minuto `:30` via `--sync-only` e ciclos completos com Telegram às 07h e 22h BRT), com regras de parcelas por banco, abatimento real de estornos em centavos, de-para estático para as 17 categorias fixas, página web mobile-first de revisão manual e disparo sob demanda do relatório no Telegram protegidos por chave (`X-API-Key`).
- R18 (E06 / prd-epic-historico-transacoes): Entregar a 3ª aba mobile-first `/transacoes` (ao lado de `/revisao` e `/limites`, sem dados financeiros no SSR e protegida por `X-API-Key`) para consulta filtrada combinável (`AND` por nome/descrição, categoria das 17 fixas, fatura `YYYY-MM`, cartão `Santander AA`/`Itaú Azul` e status revisado `confirmada`/`ignorada`) e edição retroativa controlada de categoria e status (`confirmada ↔ ignorada`) com preservação imutável de `suggested_category`, reflexo imediato no burn-rate/Telegram em centavos assinados e proteção contra sobrescrita em re-syncs futuros do Meu Pluggy.
- R19 (E07 / prd-epic-virada-ciclo-e-resiliencia-pluggy): Blindar a virada mensal do ciclo financeiro e a operação contínua do Meu Pluggy com: alocação de `PENDING` do Santander AA pelo corte real do dia 8 em BRT (mantendo Itaú Azul via `billForecastDate` intocado), prevalência do `billId` oficial com janela de reconciliação `prev_cycle_month` e anti-backfill, projeção antecipada resiliente de parcelas recorrentes do Santander AA (dias 9–10 e atrasos de `/bills`) com deduplicação forte em 3 camadas e herança corrigida de confirmação; visão dupla empilhada em 1 única mensagem resumida no Telegram nos dias 9 e 10 em BRT (07h/22h e sob demanda, respeitando teto seguro `<= 3.500` chars URL-encoded e preservando formato único nos demais dias) acompanhada de selo `Fat. YYYY-MM` e pill `Próx. fatura` em `/revisao`; monitoramento proativo de saúde dos itens Pluggy (`GET /items/{itemId}`) com alerta conciso no Telegram apenas fora do `--sync-only`; e higiene estrita de logs HTTP (`httpx`/`httpcore` em `WARNING` + remoção de query strings em erros CallMeBot).

## Constraints

- Cartões monitorados exclusivos: Santander AA (final `7444`) e Itaú Azul (final `0185`) via Meu Pluggy; operações de débito, PIX e conta corrente ficam fora do Burn-Rate.
- Extração orientada a faturas (`invoice_date` com fechamento do ciclo no dia 10 em BRT `UTC-3`) e aritmética em centavos inteiros assinados (`+` compras, `-` estornos que abatem categoria e total).
- Descarte automático de pagamentos de fatura e fantasmas `0001` na ingestão e gate de revisão manual mobile-first (`pendente` / `confirmada` / `ignorada`) com imutabilidade pós-revisão (aposentando o marcador manual `"ignorar"` do Organizze).
- Uso de FastAPI + SQLModel + PostgreSQL (SSL obrigatório) + Alembic com as 17 categorias fixas de `FALLBACK_LIMITS` e sigilo estrito de credenciais (`NFR-05` / `E05-INV-1`).

## Done when

- Epics 1–4 concluídos em produção no Railway com PostgreSQL SSL, HTTPS/TLS 1.2+, limites persistidos e entregas Telegram.
- Épico 5 (Migração Organizze → Meu Pluggy) atinge as bandas-alvo 1 semana pós-go-live: precisão vs. apps dos bancos (`E05-KR-1`: ≤ R$ 1,00 / R$ 0,00), confiabilidade dos ciclos completos com envio Telegram às 07h/22h BRT acompanhada da saúde das varreduras horárias silenciosas (`E05-KR-2`: ≥ 98% / 14 de 14 ciclos semanais) e acurácia do de-para inicial (`E05-KR-3`: ≥ 70% confirmadas sem troca).
- Integração Organizze completamente removida do código e das variáveis de ambiente de produção.
- Épico 6 (Consulta e Edição Retroativa de Transações) atinge as bandas-alvo 2 semanas pós-go-live: localização e correção no celular em ≤ 20 s (`E06-KR-1`), 100% de preservação pós-edição frente aos re-syncs do Meu Pluggy com `suggested_category` intacto e reflexo exato no burn-rate/Telegram (`E06-KR-2`) e ≥ 95% das correções realizadas pela web `/transacoes` sem SQL manual (`E06-KR-3`).
- Épico 7 (Virada de Ciclo, Visão Dupla e Resiliência Pluggy) atinge as bandas-alvo no primeiro ciclo completo de virada (dias 8–15 pós-go-live): precisão contábil na janela de virada com 0 parcelas duplicadas, 0 compras em fatura errada pós-`/bills` e diferença ≤ R$ 1,00 / R$ 0,00 vs. apps dos bancos (`E07-KR-1`), 4/4 ciclos agendados (07h/22h BRT) + sob demanda nos dias 9 e 10 entregues em 1 única mensagem empilhada sem HTTP 414 nem truncamento e 0 regressões nos demais dias (`E07-KR-2`), 100% das varreduras registrando `pluggy_item_health` seguro com sinalização proativa no Telegram para falhas/>24h e 0 envios indevidos no job `:30` (`E07-KR-3`), e 0 ocorrências de `CALLMEBOT_USER`, `itemId`, credenciais Pluggy ou linhas `INFO` de `httpx`/`httpcore` expondo relatório nos logs do Railway (`E07-KR-4`).

## Boundaries

- Uso pessoal (conta única do Bruno); sem suporte multiusuário, conta corrente, débito ou PIX.
- Interface web inicial de `/limites` entregue em `backlog/` é evoluída no Épico 5 para compartilhar o shell mobile-first com `/revisao`.
- Touch point: Webhook Apple Wallet (`/api/webhooks/transactions`) — mantido sem alteração destrutiva e isolado da soma Pluggy até reativação futura (`E05-OQ-1`); owner: epic-migracao-meu-pluggy.
- Tracer path: Varredura horária silenciosa (`:30` via `--sync-only`) e ciclos completos 07h/22h BRT no Meu Pluggy → persistência com projeção Santander / `billForecastDate` Itaú → revisão em lote no celular (`/revisao`) com opção de disparo instantâneo (`POST /api/reports/telegram`) → cálculo de burn-rate assinado em BRT → envio limpo no Telegram.

## References

- prd — _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
- prototype — _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/ux-epic-migracao-meu-pluggy.md
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/ux-epic-historico-transacoes.md
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-historico-transacoes/arch-epic-historico-transacoes.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-virada-ciclo-e-resiliencia-pluggy/arch-epic-virada-ciclo-e-resiliencia-pluggy.md
- architecture — _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
- product-brief — _bmad-output/initiative-rel-gastos-organizze/product-brief/product-brief.md
- implementation-readiness — _bmad-output/initiative-rel-gastos-organizze/implementation-readiness-report-2026-06-23/implementation-readiness-report-2026-06-23.md
- brainstorming — _bmad-output/initiative-rel-gastos-organizze/brainstorming-session-2026-06-07-10-00-00/brainstorming-session-2026-06-07-10-00-00.md

## Notes

- Decision: 2026-12-03 — Integrado `prd-v1.md` v1.1 (mantido como baseline ativo) e adotados os 4 artefatos finais do Épico 5 (`prototype-plan`, `prd-epic`, `ux-epic`, `arch-epic`); R1..R16 preservados sem renumeração para manter histórico dos Epics 1–4 concluídos. Pastas legadas v6 (`archive-v6`, `brainstorming-session-2026-06-07-10-00-00`, `implementation-readiness-report-2026-06-23`) permanecem apenas como histórico não adotado.
- Decision: 2026-12-06 — REPLAN adotando o PR #31 (`60452a7`: sincronização Pluggy horária silenciosa `:30` via `--sync-only` e botão/endpoint `POST /api/reports/telegram` em `/revisao`) após atualização dos companions (`prd-v1.md` v1.2, `prd-epic-migracao-meu-pluggy.md` v1.2.0, `ux-epic-migracao-meu-pluggy.md` v1.1.0 + `EXPERIENCE.md`/`DESIGN.md`, `arch-epic-migracao-meu-pluggy.md` v1.1.0); IDs `R1..R17` preservados sem renumeração.
- High-risk check: após 7 dias em produção do Épico 5, conferência manual do log `cycle_reconciliation` contra os apps Santander AA e Itaú Azul (`E05-KR-1`) e auditoria dos logs do Railway confirmando zero vazamento de credenciais e remoção efetiva de `TOKEN_ORGANIZZE`.
- Decision: 2026-12-07 — Adotado Épico 6 (`epic-historico-transacoes`: nova 3ª aba `/transacoes` com filtros por nome, categoria, fatura, cartão e status revisado + edição retroativa de categoria e status `confirmada ↔ ignorada`), incorporando `prd-epic-historico-transacoes.md`, `ux-epic-historico-transacoes.md` e `arch-epic-historico-transacoes.md`; `R1..R17` preservados sem renumeração e `R18` adicionado.
- Decision: 2026-12-11 — Adotado Épico 7 (`epic-virada-ciclo-e-resiliencia-pluggy`), incorporando `prd-epic-virada-ciclo-e-resiliencia-pluggy.md`, `ux-epic-virada-ciclo-e-resiliencia-pluggy.md` e `arch-epic-virada-ciclo-e-resiliencia-pluggy.md`; `R1..R18` preservados sem renumeração e `R19` adicionado. Promovidos e removidos de `Parked` os itens `E05-OQ-2` (monitoramento proativo de saúde/expiração Open Finance no Telegram) e `E06-OQ-1` (visão dupla de fatura nos dias 9 e 10 com corte real do dia 8), restando estacionado apenas `E05-OQ-1`.
- Parked: Reativação da captura Apple Wallet / Atalhos iOS + conciliação com Pluggy (`E05-OQ-1`) permanece estacionada para épico futuro por decisão do Bruno.
