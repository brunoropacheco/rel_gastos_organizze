---
type: epic
title: "Captura Instantânea de Gastos (O Shadow Hook)"
parent: initiative-rel-gastos-organizze
covers: [R1, R3, R8]
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
after: []
status: done
risk: low
---

# Captura Instantânea de Gastos (O Shadow Hook)

## Description

Configura a fundação FastAPI + SQLModel + PostgreSQL com a entidade `Transaction` e expõe o endpoint Webhook autenticado (`/api/webhooks/transactions`) para receber gastos instantâneos disparados pelos Atalhos da Apple Wallet no iOS.

## Outcome

O usuário consegue registrar seus gastos instantaneamente pelo Apple Wallet em uma base PostgreSQL segura para não perder o controle do dinheiro em tempo real.

## Requirements

- R1 (parent R1): O sistema deve expor um endpoint Webhook para receber dados de gastos do iOS.
- R2 (parent R3): O sistema deve ler notificações da Apple Wallet via automação de "Atalhos" do iOS.
- R3 (parent R8): Armazenar todas as transações em um banco de dados PostgreSQL.

## Constraints

- Conexão PostgreSQL via SSL obrigatório usando SQLModel e Alembic, sem expor credenciais em logs.
- Autenticação obrigatória via header `X-API-Key` rejeitando chamadas inválidas com 401/403.

## Done when

- O servidor FastAPI inicia conectado ao PostgreSQL via SSL com a tabela `Transaction` migrada.
- POST autenticado para `/api/webhooks/transactions` persiste a transação e requisições sem chave válida retornam 401/403.

## Boundaries

- Sincronização com o Organizze e deduplicação pertencem ao Epic 2; provisionamento em produção pertence ao Epic 4.

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md, section Requirements
- architecture — _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md

## Notes

- Retrospective: epic-1-retrospective marcada como `done` em `archive-v6/sprint-status.yaml` (sem arquivo markdown de retrospectiva na v6).
