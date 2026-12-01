---
type: epic
title: "Sincronização e Conciliação com o Organizze"
parent: initiative-rel-gastos-organizze
covers: [R2, R4]
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
after: []
status: done
risk: low
---

# Sincronização e Conciliação com o Organizze

## Description

Implementa a rotina periódica de sincronização com a API v2 do Organizze orientada a faturas de cartões autorizados e o algoritmo de conciliação/deduplicação para mesclar transações do Organizze com gastos já capturados via Apple Wallet.

## Outcome

O sistema integra gastos instantâneos do Apple Wallet com a consolidação oficial do Organizze garantindo zero duplicidades na base financeira.

## Requirements

- R1 (parent R2): O sistema deve sincronizar periodicamente com a API Organizze (v2) para validar gastos manuais ou futuras parcelas.
- R2 (parent R4): Conciliação Automática: identificar e mesclar gastos capturados via Webhook com os que aparecerem posteriormente na API do Organizze (evitando duplicidade), usando valor, data e similaridade de descrição.

## Constraints

- Filtrar exclusivamente faturas dos cartões de crédito autorizados (ex.: Itaú Azul e Santander AA).
- Descartar transações com `ignorar` em `notes` ou `deb._autom._de_fatura` na descrição e registrar `invoice_date` e dados de parcelamento.
- Tratar falhas de rede e rate-limit da API do Organizze de forma graciosa sem interromper o servidor.

## Done when

- A sincronização busca faturas dos cartões autorizados na API v2 do Organizze respeitando filtros de exclusão e parcelamento.
- Transações correspondentes a gastos já recebidos pelo Webhook são conciliadas sem duplicação, enquanto despesas exclusivas do Organizze são persistidas.

## Boundaries

- Cálculos de burn-rate e envio no Telegram pertencem ao Epic 3.

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md, section Requirements
- architecture — _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
