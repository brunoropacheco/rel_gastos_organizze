---
type: initiative
title: "Co-Piloto Financeiro Organizze (rel_gastos_organizze)"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/product-brief/product-brief.md
after: []
status: done
risk: low
---

# Co-Piloto Financeiro Organizze (rel_gastos_organizze)

## Description

Sistema de inteligência financeira pessoal que integra a API v2 do Organizze com captura instantânea de gastos via Apple Wallet (Atalhos do iOS), persistência em PostgreSQL e notificações preditivas via Telegram (CallMeBot), oferecendo consciência situacional diária e projeção de fechamento mensal.

## Outcome

O usuário (Bruno) obtém visibilidade diária e preditiva sobre seus gastos de cartão de crédito sem duplicidades, com 100% dos gastos da Apple Wallet capturados e recebimento do relatório matinal até às 09:00 no Telegram.

## Requirements

- R1 (FR-01): O sistema deve expor um endpoint Webhook para receber dados de gastos do iOS.
- R2 (FR-02): O sistema deve sincronizar periodicamente com a API Organizze (v2) para validar gastos manuais ou futuras parcelas.
- R3 (FR-03): O sistema deve ler notificações da Apple Wallet via automação de "Atalhos" do iOS.
- R4 (FR-04): Conciliação Automática: identificar e mesclar gastos capturados via Webhook com os que aparecerem posteriormente na API do Organizze (evitando duplicidade), usando valor, data e similaridade de descrição.
- R5 (FR-05): Calcular o Burn-Rate Velocity (Média de gastos diários vs. Dias restantes).
- R6 (FR-06): Projetar o saldo final de mês considerando gastos fixos já lançados no Organizze.
- R7 (FR-07): Gerar o Gráfico Burn-down Textual para envio via Telegram.
- R8 (FR-08): Armazenar todas as transações em um banco de dados PostgreSQL.
- R9 (FR-09): O sistema deve ler os limites de categoria diretamente de uma tabela de configuração no PostgreSQL.
- R10 (NFR-01): O servidor Python deve estar disponível 24/7 rodando em Docker/Railway.
- R11 (NFR-02): Toda comunicação (Webhook, APIs) deve obrigatoriamente utilizar HTTPS/TLS 1.2+.
- R12 (NFR-03): O endpoint de recepção de gastos deve exigir um Token de Autenticação (API Key) no Header, configurado via Atalhos do iOS.
- R13 (NFR-04): O banco de dados PostgreSQL deve utilizar conexões SSL obrigatórias.
- R14 (NFR-05): Uso estrito de variáveis de ambiente para tokens (Organizze, Postgres, CallMeBot); credenciais nunca devem aparecer em logs.
- R15 (NFR-06): O sistema deve anonimizar ou omitir valores sensíveis em logs de depuração.
- R16 (NFR-07): O banco de dados deve possuir rotina de backup automático para evitar perda de dados históricos.

## Constraints

- Filtro exclusivo de cartões de crédito monitorados (Itaú Azul e Santander AA); operações de débito/conta corrente ficam fora do Burn-Rate.
- Extração orientada a faturas (`invoice_date` com fechamento do ciclo no dia 10) e cálculo em valores absolutos.
- Exclusão de transações com `ignorar` em `notes` ou `deb._autom._de_fatura` na descrição.
- Uso de FastAPI + SQLModel + PostgreSQL + Alembic em tabela consolidada `Transaction` e fallback interno de limites por categoria.

## Done when

- 100% dos gastos capturados via Apple Wallet são recebidos e persistidos no PostgreSQL via Webhook autenticado.
- Sincronização periódica com a API v2 do Organizze concilia e deduplica transações sem duplicidades.
- Relatório matinal com Burn-Rate Velocity, projeção mensal e gráfico burn-down textual é entregue diariamente via Telegram (CallMeBot).
- Aplicação e banco PostgreSQL operam em produção no Railway com HTTPS/TLS 1.2+, SSL e rotinas CRON agendadas.

## Boundaries

- Uso pessoal (conta única Organizze); sem suporte multiusuário.
- Interface web inicial de limites foi tratada como entrega avulsa posterior no `backlog/`.

## References

- prd — _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
- architecture — _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
- product-brief — _bmad-output/initiative-rel-gastos-organizze/product-brief/product-brief.md
- implementation-readiness — _bmad-output/initiative-rel-gastos-organizze/implementation-readiness-report-2026-06-23/implementation-readiness-report-2026-06-23.md
- brainstorming — _bmad-output/initiative-rel-gastos-organizze/brainstorming-session-2026-06-07-10-00-00/brainstorming-session-2026-06-07-10-00-00.md
