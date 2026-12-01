---
type: epic
title: "Inteligência Financeira e Relatório Matinal (O Navigator)"
parent: initiative-rel-gastos-organizze
covers: [R5, R6, R7, R9]
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
after: []
status: done
risk: low
---

# Inteligência Financeira e Relatório Matinal (O Navigator)

## Description

Lê os limites mensais de categoria no PostgreSQL (com fallback seguro), calcula o Burn-Rate Velocity e a projeção de fechamento do ciclo do dia 10 com base em `invoice_date`, e gera/envia o gráfico burn-down textual via Telegram (CallMeBot).

## Outcome

O usuário recebe diariamente no Telegram uma análise preditiva clara mostrando quanto ainda pode gastar por dia e o impacto de parcelas futuras para manter suas metas financeiras.

## Requirements

- R1 (parent R5): Calcular o Burn-Rate Velocity (Média de gastos diários vs. Dias restantes).
- R2 (parent R6): Projetar o saldo final de mês considerando gastos fixos já lançados no Organizze.
- R3 (parent R7): Gerar o Gráfico Burn-down Textual para envio via Telegram.
- R4 (parent R9): O sistema deve ler os limites de categoria diretamente de uma tabela de configuração no PostgreSQL.

## Constraints

- Agrupar transações pela fatura de vencimento (`invoice_date`) respeitando o fechamento de ciclo no dia 10 e valores absolutos.
- Aplicar fallback interno de limites caso a tabela `Limits` não possua registros para uma categoria.
- Enviar via HTTP TLS 1.2+ para o CallMeBot autenticando por variável de ambiente, sem expor dados sensíveis em logs em caso de falha.

## Done when

- O `intel_service` carrega limites do PostgreSQL com fallback, calcula burn-rate diário e projeta o saldo do ciclo do dia 10.
- O `notify_service` gera o sumário textual/ASCII com contagem de parcelas (incluindo últimas parcelas) e envia via CallMeBot/Telegram sem vazar credenciais.

## Boundaries

- Agendamento CRON em produção pertence ao Epic 4; interface web de edição de limites vive como item avulso em `backlog/`.

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md, section Requirements
- architecture — _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
