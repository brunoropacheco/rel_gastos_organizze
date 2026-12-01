---
type: epic
title: "Implantação e Operação (Go-Live)"
parent: initiative-rel-gastos-organizze
covers: [R10, R11, R12, R13, R14, R15, R16]
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
after: []
status: done
risk: low
---

# Implantação e Operação (Go-Live)

## Description

Coloca o sistema em produção no Railway com PostgreSQL provisionado e migrado, API FastAPI containerizada via Docker sob HTTPS/TLS 1.2+, automação de Atalhos do iOS (Apple Wallet) conectada e rotinas CRON agendadas.

## Outcome

O sistema roda 24/7 em produção no Railway conectando banco PostgreSQL, API FastAPI, Atalho do iOS e disparos automáticos no Telegram para uso real contínuo.

## Requirements

- R1 (parent R10): O servidor Python deve estar disponível 24/7 rodando em Docker/Railway.
- R2 (parent R11): Toda comunicação (Webhook, APIs) deve obrigatoriamente utilizar HTTPS/TLS 1.2+.
- R3 (parent R12): O endpoint de recepção de gastos deve exigir um Token de Autenticação (API Key) no Header, configurado via Atalhos do iOS.
- R4 (parent R13): O banco de dados PostgreSQL deve utilizar conexões SSL obrigatórias.
- R5 (parent R14): Uso estrito de variáveis de ambiente para tokens (Organizze, Postgres, CallMeBot); credenciais nunca devem aparecer em logs.
- R6 (parent R15): O sistema deve anonimizar ou omitir valores sensíveis em logs de depuração.
- R7 (parent R16): O banco de dados deve possuir rotina de backup automático para evitar perda de dados históricos.

## Constraints

- Todas as credenciais gerenciadas exclusivamente via variáveis de ambiente no Railway.
- Comunicação obrigatória sobre HTTPS/TLS 1.2+ e PostgreSQL com SSL.

## Done when

- PostgreSQL no Railway está ativo com migrações Alembic aplicadas (`Transaction` e `Limits`) e backup habilitado.
- API FastAPI responde via HTTPS no Railway (`/` e `/docs`), o Atalho do iOS envia compras autenticadas com sucesso e as rotinas CRON executam automaticamente.

## Boundaries

- Novas funcionalidades pós-go-live entram como novos épicos ou entregas em `backlog/`.

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md, section Requirements
- architecture — _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
