---
id: 1
type: story
title: "Ingestão Pluggy por banco, corte do Organizze e parcelas automáticas"
parent: epic-migracao-meu-pluggy
covers: [R1, R2, R3, R4, R5]
after: []
refined: true
hitl: true
risk: high
---

# Ingestão Pluggy por banco, corte do Organizze e parcelas automáticas

## Description

Esta story realiza o corte limpo da sincronização descontinuada do Organizze para a API pessoal do Meu Pluggy nos cartões Santander AA (final `7444`) e Itaú Azul (final `0185`), cobrindo fatura atual e futuras. Ela prepara o schema limpo de transações com sinal preservado, aplica as regras assimétricas de parcelas por banco e entrega a fila `pendente` (com sugestão do de-para estático) e o resumo estruturado de varredura consumidos pelas stories 2 e 3. Antes do deploy em produção, Bruno realiza a etapa manual de configurar as variáveis `PLUGGY_*` no Railway e remover `TOKEN_ORGANIZZE`.

## Requirements

1. **Corte limpo do schema e remoção do Organizze** (R1 / E05-FR-01)
   **Given** o banco contém transações históricas do Organizze e limites configurados nas 17 categorias fixas, e o ambiente tem as credenciais Pluggy configuradas (sem credencial do Organizze)
   **When** a migração de banco é aplicada e uma varredura de sincronização é executada
   **Then** todas as linhas legadas da tabela de transações são removidas preservando integralmente os limites cadastrados
   **And** a sincronização autentica apenas na API Meu Pluggy e consulta exclusivamente os cartões Santander AA (`santander_aa`) e Itaú Azul (`itau_azul`) via faturas e transações paginadas por cursor, sem nenhuma chamada ou dependência ativa do Organizze nem dos scripts temporários de spike.

2. **Recorte temporal da fatura atual e futuras** (R1 / E05-FR-02)
   **Given** o Meu Pluggy retorna faturas fechadas de ciclos anteriores, a última fatura fechada do Santander AA e lançamentos `PENDING` da fatura aberta atual e futuras (incluindo lançamentos `PENDING` do Santander AA cujo `billForecastDate` aponta para o mês anterior)
   **When** a varredura processa os dois cartões
   **Then** nenhuma transação de ciclos encerrados anteriores ao ciclo atual (regra do dia 10 em BRT `UTC-3`) é persistida na fila de revisão
   **And** os lançamentos `PENDING` do Santander AA são alocados ao mês aberto do cartão ignorando `billForecastDate` do mês anterior, a última fatura fechada do Santander AA é lida apenas em memória como referência para projeção de parcelas, e faturas do ciclo atual já fechadas (ex.: fechamento dias 09–10) e lançamentos futuros válidos são ingeridos normalmente.

3. **Descarte automático de pagamentos de fatura e fantasmas** (R1 / E05-FR-03)
   **Given** o retorno do Meu Pluggy inclui pagamentos de fatura (`PAGAMENTO DE FATURA` / categoria `Credit card payment` no Santander; `PAGAMENTO COM SALDO` / `Transfers` negativos no Itaú) e registros fantasmas do Santander (`billForecastDate` iniciando em `"0001"` e `billPostDate` nulo)
   **When** a varredura ingere os lançamentos
   **Then** todos os pagamentos de fatura e registros fantasmas são descartados antes da persistência e contabilizados separadamente no resumo da varredura.

4. **Normalização de compras e estornos em centavos assinados** (R2 / E05-FR-04)
   **Given** o Meu Pluggy retorna compras com valor positivo e estornos/reembolsos reais com valor negativo
   **When** a varredura persiste esses lançamentos
   **Then** compras são gravadas como inteiros positivos em centavos e estornos como inteiros negativos em centavos sem erro de validação de valor mínimo nem conversão em ponto flutuante.

5. **Projeção e promoção in-place de parcelas no Santander AA** (R2 / E05-FR-05)
   **Given** a última fatura fechada do Santander AA contém parcelas com `installmentNumber < totalInstallments` ausentes em `PENDING` (incluindo o caso de duas compras distintas no mesmo estabelecimento e mesma fração de parcela), sendo uma com a parcela anterior já `confirmada` no banco e outra sem confirmação prévia (1º ciclo pós-cutover)
   **When** a varredura executa no ciclo aberto e, posteriormente, executa novamente após o fechamento da fatura trazendo as parcelas reais
   **Then** no ciclo aberto o sistema cria projeções distintas sem colisão (`is_projected = true`) alocadas ao mês aberto do cartão — nascendo `confirmada` com categoria herdada quando a parcela anterior já estava confirmada e `pendente` com sugestão do de-para quando não estava
   **And** ao chegarem as parcelas reais no fechamento, cada projeção correspondente é promovida in-place para transação real (`is_projected = false`, ID externo preenchido) sem duplicar o valor na fatura e preservando integralmente `category_name`, `suggested_category` e `review_status` (`confirmada`, `pendente` ou `ignorada`).

6. **Alocação por `billForecastDate` no Itaú Azul sem projeção artificial** (R2 / E05-FR-05)
   **Given** o Itaú Azul retorna lançamentos `PENDING` com `billForecastDate` na fatura atual e parcelas antecipadas com `billForecastDate` em meses futuros
   **When** a varredura processa o cartão Itaú Azul
   **Then** cada lançamento recebe data de fatura correspondente ao mês de `billForecastDate` (mantendo parcelas futuras fora do ciclo atual) e nenhuma projeção sintética é gerada para o Itaú Azul.

7. **De-para estático puro, deduplicação e imutabilidade pós-revisão** (R3 / E05-FR-06, E05-FR-07)
   **Given** chegam transações novas com categorias Pluggy mapeadas e não mapeadas (ou nulas), além de uma transação já existente cujo status no banco é `confirmada` ou `ignorada` que mudou de `PENDING` para fatura fechada
   **When** a varredura persiste e atualiza os registros
   **Then** toda transação nova nasce com status `pendente` e sugestão válida dentre as 17 categorias fixas (fallback `"outros"`, sem regras por estabelecimento nem aprendizado) gravada em `suggested_category`
   **And** a transação já revisada é conciliada pelo ID único Pluggy sem duplicar, atualizando metadados de fatura sem alterar `category_name`, `suggested_category`, `review_status` ou `reviewed_at`.

8. **Resiliência a falhas da API Pluggy e proteção de segredos** (R4 / E05-FR-12)
   **Given** a API Meu Pluggy retorna erro de autenticação (`401`/`403`), expiração de consentimento Open Finance em um dos cartões enquanto o outro responde normalmente, limite de requisições (`429`), erro de servidor (`5xx`), timeout de rede ou loop de cursor de paginação
   **When** a varredura executa
   **Then** falhas transitórias aplicam no máximo 2 tentativas (sem retry em `401`/`403`), a paginação respeita o teto de páginas e detecção de cursor repetido, o cartão com falha sofre rollback isolado preservando o banco intacto (concluindo o outro cartão com `status=partial` quando apenas um falha) e nenhum segredo (`client_secret`, `api_key`, senha de banco) aparece em logs ou exceções.

9. **Telemetria estruturada de varredura (`E05-M1`)** (R5 / E05-M1)
   **Given** uma execução completa ou parcialmente com erro da varredura Pluggy
   **When** o serviço conclui o processamento dos cartões
   **Then** retorna e registra o resumo estruturado (`pluggy_sync_summary`) com status (`ok`/`partial`/`error`), cartões processados e contagens de novas pendentes, projetadas confirmadas, projetadas pendentes, reconciliadas e descartadas (pagamentos, fantasmas e históricas), sem valores monetários individuais nem credenciais, pronto para a story 3 acoplar o status do envio Telegram.

10. **Configuração operacional de variáveis em produção (HITL)** (R1, R4 / E05-FR-01, E05-FR-12)
    **Given** o código da migração está pronto para subir no Railway
    **When** Bruno configura as variáveis obrigatórias `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID_SANTANDER`, `PLUGGY_ITEM_ID_ITAU` (e opcionais `PLUGGY_ACCOUNT_ID_*`) e remove `TOKEN_ORGANIZZE` no painel do Railway
    **Then** a aplicação inicializa sem erro de configuração e executa a migração de banco e a primeira varredura Pluggy com sucesso.

## Boundaries

- Must not change: tabela de limites (`Limits`) e valores das 17 categorias configuradas pelo Bruno; contrato de autenticação `X-API-Key` compartilhado pela aplicação; preservação da rota de webhook Apple Wallet sem remoção destrutiva (apenas isolada do pipeline Pluggy); manutenção de `movimentacoes_bruno_20240201_20261231.xls` fora do Git.
- Fora desta story: interface web `/revisao` e evolução visual de `/limites` (Story 2); atualização do cálculo de burn-rate assinado, formatação Telegram e horários de cron 07h/22h BRT (Story 3).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-migracao-meu-pluggy/epic-migracao-meu-pluggy.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md, section Requirements (E05-FR-01..07, E05-FR-12) and Instrumentation (E05-M1)
- prototype — _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md, section Outcome
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md, section Invariants and decisions (AD-1, AD-2, AD-3, AD-4, AD-7), Data schema and migrations and Component and state flows

## Notes

- High-risk check: após 7 dias em produção, conferir `cycle_reconciliation` contra os apps Santander AA e Itaú Azul (`E05-KR-1`) e auditar logs do Railway confirmando zero credenciais expostas e remoção efetiva de `TOKEN_ORGANIZZE`.
- Limpeza acordada pelo Bruno (ver `arch-epic` seção Codebase grounding): remover os módulos legados do Organizze e os scripts de spike (`scripts/spike_pluggy.py`, `scripts/pluggy_proxima_fatura.py`, `test_organizze_api.py`, cliente/schema/testes do Organizze).
- Handoff `R5` (`E05-M1`): esta story produz as contagens estruturadas de sync; a Story 3 acopla `telegram=<ok|error>` no log final do ciclo.
- HITL: Bruno deve cadastrar as variáveis `PLUGGY_*` e remover `TOKEN_ORGANIZZE` no Railway antes do deploy em produção (`E05-ARCH-OQ-1`) e manter o arquivo `.xls` fora do Git (`E05-OQ-3`).
