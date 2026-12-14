---
id: 3
type: story
title: "Motor de burn-rate com gate de revisão, abatimento de estornos e cadência 07h/22h"
parent: epic-migracao-meu-pluggy
covers: [R9, R10, R11]
after: [1, 2]
refined: true
hitl: false
risk: medium
---

# Motor de burn-rate com gate de revisão, abatimento de estornos e cadência 07h/22h

## Description

Esta story fecha o ciclo ponta a ponta do Épico 5 atualizando o motor de burn-rate, a formatação da mensagem do Telegram e o agendamento do container para a nova operação via Meu Pluggy. Ela consome exclusivamente os lançamentos confirmados pelas Stories 1 e 2 com aritmética assinada em centavos no fuso BRT (`UTC-3`), agenda os disparos para 07:00 e 22:00 BRT com envio resiliente mesmo em falha pontual do Pluggy e emite os logs estruturados de conferência por cartão e fechamento do ciclo.

## Requirements

1. **Gate de revisão e isolamento de webhooks no burn-rate** (R9 / E05-FR-08)
   **Given** o banco possui na fatura do ciclo atual transações Pluggy e projetadas `confirmadas`, transações `pendentes`, transações `ignoradas` e transações de origem `webhook`, além de uma parcela futura do Itaú Azul já `confirmada` com data de fatura em ciclo futuro
   **When** o cálculo de burn-rate e contadores de parcelados é executado
   **Then** apenas transações com origem Pluggy/projetada, status `confirmada` e data de fatura pertencente ao ciclo atual compõem o gasto total, o gasto por categoria, o saldo restante, a meta diária e as contagens de parcelados/última parcela, ignorando completamente `pendentes`, `ignoradas`, `webhook` e parcelas confirmadas de ciclos futuros.

2. **Aritmética assinada de estornos e barra de categoria no Telegram** (R9 / E05-FR-08)
   **Given** uma categoria possui estorno confirmado maior que as compras confirmadas no ciclo atual (resultando em gasto líquido negativo na categoria)
   **When** o motor calcula o burn-rate e formata a mensagem textual do Telegram
   **Then** o gasto líquido negativo abate o gasto total da fatura e amplia o saldo livre da categoria e do orçamento mensal (sem aplicar `abs()`)
   **And** a barra de progresso visual da categoria no Telegram renderiza `0%` preenchido em vez de barra cheia.

3. **Calendário de fechamento dia 10 em BRT (`UTC-3`)** (R9 / E05-FR-08)
   **Given** o relógio do servidor marca 22:00 BRT do dia 10 (que já corresponde a 01:00 UTC do dia 11) e nenhuma data de referência explícita foi fornecida
   **When** o cálculo de burn-rate determina o ciclo vigente
   **Then** a data de referência padrão utiliza BRT (`UTC-3`), mantendo o ciclo no mês corrente do dia 10 sem virar prematuramente para o mês seguinte.

4. **Agendamento 07h/22h BRT, relatório limpo e resiliência do Telegram** (R10, R5 / E05-FR-11, E05-M1)
   **Given** o container agendado dispara a rotina periódica e ocorre sucesso normal, falha temporária na API Meu Pluggy ou falha no envio ao Telegram (CallMeBot)
   **When** a rotina agendada executa o ciclo (07:00 BRT / `0 10 * * *` UTC e 22:00 BRT / `0 1 * * *` UTC)
   **Then** os horários antigos (21:00 e 10:22 BRT) não existem mais no agendamento
   **And** mesmo quando a sincronização Pluggy falha, a rotina preserva o banco intacto, prossegue calculando o burn-rate sobre o último estado confirmado e dispara o relatório limpo no Telegram sem nenhum aviso ou contador de itens pendentes; e quando o envio ao Telegram falha, os dados sincronizados permanecem salvos no banco sem vazar credenciais (`CALLMEBOT_USER`)
   **And** o fechamento do ciclo registra o resumo `pluggy_sync_summary` incluindo `telegram=ok` ou `telegram=error` conforme o resultado do envio, sem expor credenciais.

5. **Telemetria de conferência de fechamento por cartão (`E05-M3`)** (R11 / E05-M3)
   **Given** existem transações confirmadas, parcelas projetadas confirmadas do Santander AA, confirmadas do Itaú Azul e itens `pendentes` no ciclo atual
   **When** o cálculo de burn-rate executa no ciclo agendado
   **Then** o sistema registra nos logs da aplicação o evento estruturado `cycle_reconciliation` contendo o ciclo (`YYYY-MM`), total confirmado e total projetado do Santander AA em centavos, total confirmado do Itaú Azul em centavos e contagem/total de pendentes em centavos (para conferência contra os apps bancários em `E05-KR-1`), sem incluir essas contagens de pendências no texto enviado ao Telegram.

## Boundaries

- Must not change: preservação de `env >> /etc/environment` no script de entrada do container para o cron enxergar variáveis do Railway; formato geral da mensagem burn-down no Telegram (exceto correção da barra de categoria negativa e manutenção sem avisos de pendências); conjunto fixo das 17 categorias de limites e fallback de leitura.
- Fora desta story: envio de alertas de itens pendentes ou de consentimento Open Finance expirado no Telegram (`E05-OQ-2`); alterações de schema ou ingestão Pluggy (Story 1); interface web `/revisao` e `/limites` (Story 2).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-migracao-meu-pluggy/epic-migracao-meu-pluggy.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md, section Requirements (E05-FR-08, E05-FR-11) and Instrumentation (E05-M1, E05-M3)
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md, section Story seam contracts, Component and state flows and Invariants and decisions (AD-1, AD-3, AD-5, AD-7)

## Notes

- Handoff `R5` (`E05-M1`): consome o resumo retornado pela Story 1 na execução do ciclo agendado para emitir/completar o campo `telegram=<ok|error>` no log `pluggy_sync_summary`.
- Decision herdada do épico (2026-12-04): depende de Story 1 e Story 2 para garantir que o filtro `confirmada`-only e o novo cron não subam em produção antes de `/revisao` estar disponível.
