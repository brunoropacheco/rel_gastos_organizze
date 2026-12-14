---
title: "Epic PRD — Migração Organizze para Meu Pluggy"
template: prd-epic
version: 1.2.0
status: final
created: "2026-12-03"
updated: "2026-12-06"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md
  - movimentacoes_bruno_20240201_20261231.xls
  - src/app/services/sync_service.py
  - src/app/services/intel_service.py
  - src/app/services/notify_service.py
  - src/app/services/report_service.py
  - src/app/models/transaction.py
  - src/app/api/webhooks.py
  - src/app/api/limits.py
  - src/app/api/reports.py
  - src/app/api/web_shell.py
  - src/scripts/run_cron.py
  - Dockerfile
---

# Epic PRD — Migração Organizze para Meu Pluggy

## Table of Contents

- [Context](#context) — objetivo, escopo, metas por banda e invariantes do épico E05
- [Journeys and flows](#journeys-and-flows) — varredura horária silenciosa, ciclos 07h/22h no Telegram, revisão mobile-first e relatório sob demanda
- [Requirements](#requirements) — requisitos funcionais testáveis (`E05-FR-01` a `E05-FR-12`)
- [Rules, edge cases and failure modes](#rules-edge-cases-and-failure-modes) — ciclo de vida, regras por banco, de-para e falhas
- [Instrumentation](#instrumentation) — telemetria e verificação das metas após 1 semana
- [Seams](#seams) — integrações externas e fronteiras com o sistema existente
- [Changes to the parent](#changes-to-the-parent) — impactos no PRD pai e na iniciativa
- [Chunky story slice map](#chunky-story-slice-map) — fatiamento por jornada e matriz 100% de cobertura
- [Open questions](#open-questions) — itens estacionados para épicos futuros e decisões em aberto

## Context

- **Documento pai:** [PRD — Co-Piloto Financeiro Organizze](../prd-v1/prd-v1.md) (requisitos herdados de relatório burn-down `FR-05`/`FR-07`, limites em PostgreSQL `FR-08`/`FR-09` e segurança `NFR-01` a `NFR-07`) e [Iniciativa rel_gastos_organizze](../initiative-rel-gastos-organizze.md).
- **Evidência técnica prévia:** [Prototype Plan — Validação da API do Meu Pluggy](../prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md) (`veredito: proven` nos dois cartões monitorados) e histórico de referência em [movimentacoes_bruno_20240201_20261231.xls](../../../movimentacoes_bruno_20240201_20261231.xls).
- **Objetivo do épico (`E05`):** Substituir integralmente a sincronização descontinuada da API v2 do Organizze (assinatura encerrada) pela API pessoal do **Meu Pluggy** para os cartões **Santander AA** (final `7444`) e **Itaú Azul** (final `0185`), assumindo a **fatura atual e futuras** com **varredura horária silenciosa** no minuto `:30` (`--sync-only`, sem Telegram) para manter a fila de revisão sempre atualizada, **ciclos completos 2x/dia** (07h e 22h BRT) com envio do relatório burn-down no Telegram, de-para automático para as 17 categorias fixas, página web mobile-first `/revisao` (com botão sob demanda **"Gerar relatório no Telegram"**), abatimento real de estornos e projeção automática de parcelas recorrentes no Santander.
- **Fora de escopo neste épico:**
  - Captura instantânea e conciliação via **Apple Wallet / iOS Shortcuts** (substituída por ora pela varredura horária silenciosa e pelos ciclos completos 2x/dia; estacionada para épico futuro).
  - Carga ou importação retroativa de faturas passadas (nem do Pluggy nem do arquivo `.xls` exportado do Organizze).
  - Aprendizado automático ou regras por estabelecimento ("não precisa aprender").
  - Filtros de busca ou tela de histórico completo na página web (consultas históricas ficam no app do Pluggy).
  - Aviso ou contador de itens pendentes de revisão no relatório do Telegram.
  - Conta corrente, débito, PIX, outros cartões ou multiusuário.
- **Metas de sucesso (medidas 1 semana após ir ao ar):**

| Key Result | Passável | Bom | Excelente | Como medir em produção |
| --- | --- | --- | --- | --- |
| **E05-KR-1 — Precisão da fatura vs. banco** | Diferença ≤ R$ 50,00 | Diferença ≤ R$ 1,00 | Diferença = R$ 0,00 (centavo a centavo) | Comparar soma das transações confirmadas + parcelas projetadas da fatura atual com os apps Santander AA e Itaú Azul (descontando apenas pendentes de revisão). |
| **E05-KR-2 — Confiabilidade da varredura 2x/dia** | ≥ 90% dos ciclos | ≥ 98% dos ciclos | 100% (14/14 envios na semana) | Contar nos logs de execução os 14/14 ciclos completos semanais concluídos com sync + envio Telegram às 07h e 22h BRT (`pluggy_sync_summary ... telegram=ok`), acompanhados da saúde das varreduras horárias silenciosas (`hourly_sync_run` em `E05-M1`). |
| **E05-KR-3 — Acerto do de-para inicial** | ≥ 50% confirmadas sem troca | ≥ 70% confirmadas sem troca | ≥ 85% confirmadas sem troca | Razão entre transações confirmadas mantendo a categoria sugerida e o total de transações confirmadas na semana. |

- **Invariantes que regem este épico:**
  - **E05-INV-1 — Sigilo de credenciais:** Nenhuma credencial Pluggy, PostgreSQL, CallMeBot ou chave de acesso aparece em código, logs, respostas HTTP ou repositório (herdado de [NFR-05](../prd-v1/prd-v1.md#5-requisitos-não-funcionais-nfrs)).
  - **E05-INV-2 — Aritmética em centavos inteiros:** Todo valor monetário é persistido e somado em centavos inteiros (`int`), preservando sinal para permitir abatimento de estornos sem erro de ponto flutuante.
  - **E05-INV-3 — Gate de revisão:** Nenhuma transação nova vinda do Pluggy entra no cálculo do burn-rate/Telegram antes de ser confirmada ou reclassificada pelo Bruno (exceto parcelas projetadas que herdam confirmação da parcela anterior).
  - **E05-INV-4 — Imutabilidade pós-revisão:** Varreduras subsequentes do Pluggy nunca sobrescrevem a categoria ou o status de uma transação já `confirmada` ou `ignorada` pelo Bruno.
  - **E05-INV-5 — Escopo exclusivo de cartões e 17 categorias:** Apenas Santander AA e Itaú Azul entram no pipeline; todas as categorias confirmadas pertencem ao conjunto fixo das 17 categorias de limites.

## Journeys and flows

```mermaid
flowchart TD
    A1["Varredura horária silenciosa (:30 UTC · --sync-only)"] --> B["Consulta Pluggy (Santander AA e Itaú Azul)"]
    A2["Ciclo completo agendado (07h / 22h BRT)"] --> B
    B --> C{"Pagamento de fatura ou fantasma 0001?"}
    C -- Sim --> D["Descarta na ingestão"]
    C -- Não --> E["Normaliza sinal (+ compra / - estorno) e data da fatura"]
    E --> F{"Santander: parcela recorrente faltante em PENDING?"}
    F -- Sim --> G["Projeta parcela atual herdando categoria da parcela anterior"]
    F -- Não --> H["Aplica de-para Pluggy → 17 categorias"]
    G --> I["Persiste projeção (confirmada se anterior confirmada; senão pendente)"]
    H --> J{"Transação já existe?"}
    J -- Já confirmada/ignorada --> K["Preserva categoria e status do Bruno"]
    J -- Nova --> L["Persiste como PENDENTE (fora do Telegram)"]
    I --> S{"Ciclo horário --sync-only?"}
    K --> S
    S -- Sim --> Z["Encerra com log hourly_sync_run (sem burn-rate nem Telegram)"]
    S -->|"Não (07h / 22h BRT)"| Q["Motor Burn-Rate (apenas CONFIRMADA da fatura atual)"]
    L --> M["Bruno abre /revisao mobile-first"]
    M --> N{"Ação do Bruno"}
    N -- Confirmar ou trocar categoria --> O["Status CONFIRMADA (entra no burn-rate)"]
    N -- Ignorar --> P["Status IGNORADA (sai da fila e fica fora)"]
    N -->|"Botão Gerar relatório no Telegram (X-API-Key)"| T["POST /api/reports/telegram (lock contra concorrência)"]
    O --> Q
    T --> Q
    Q --> R["Envia relatório Burn-Down no Telegram (07h / 22h BRT ou sob demanda)"]
```

### E05-UJ-1 — Varredura Horária Silenciosa, Ciclos 2x/dia e Relatório Burn-Down no Telegram
- **Protagonista e contexto:** Bruno, acompanhando o orçamento mensal dos cartões Santander AA e Itaú Azul de manhã (07h BRT) e à noite (22h BRT), com a fila de `/revisao` mantida atualizada ao longo do dia sem depender do Organizze nem do atalho do Apple Wallet.
- **Ponto de partida:** (a) Minuto `:30` de cada hora (`30 * * * *` UTC, `run_hourly_sync()` via `--sync-only`, sem colidir com os horários cheios das 07h/22h BRT); ou (b) 07:00 BRT e 22:00 BRT (`run_jobs()`).
- **Passos:**
  1. Tanto na varredura horária silenciosa (`:30`) quanto nos ciclos completos (07h/22h BRT), o sistema consulta os cartões Santander AA e Itaú Azul via Meu Pluggy, buscando a fatura atual e futuras (mais a última fatura fechada do Santander apenas como base de projeção de parcelas recorrentes) (`E05-FR-01`, `E05-FR-02`, `E05-FR-11`).
  2. Em ambos os modos, o sistema descarta pagamentos de fatura e registros fantasmas, normaliza compras (`+`) e estornos (`-`), evita duplicar parcelas futuras do Itaú e projeta automaticamente as parcelas recorrentes em aberto do Santander herdando a categoria da parcela anterior (`E05-FR-03`, `E05-FR-04`, `E05-FR-05`).
  3. Cada lançamento novo recebe uma sugestão inicial via de-para estático para as 17 categorias e é salvo como `pendente` (fora do cálculo), enquanto lançamentos já `confirmados` ou `ignorados` preservam integralmente a decisão do Bruno (`E05-FR-06`, `E05-FR-07`). Na varredura horária (`--sync-only`), o processo encerra neste ponto com o log estruturado `hourly_sync_run pluggy_sync_summary ...`, **sem** calcular burn-rate e **sem** enviar Telegram (`E05-FR-11`).
  4. Nos ciclos completos das 07h e 22h BRT, o cálculo de burn-rate soma apenas os lançamentos `confirmados` (incluindo parcelas projetadas confirmadas) da fatura atual (fechamento dia 10), abatendo estornos na respectiva categoria e no total (`E05-FR-05`, `E05-FR-08`).
  5. **Momento de valor:** Bruno encontra compras novas disponíveis em `/revisao` de hora em hora sem spam de notificações, e recebe no Telegram às 07h e às 22h BRT o gráfico burn-down atualizado com total gasto, saldo restante, meta diária, contagem de parcelados/última parcela e saldo livre por categoria — sem ruído de itens pendentes (`E05-FR-11`).
- **Resolução:** Bruno sabe exatamente quanto ainda pode gastar por dia e por categoria sem abrir os apps dos dois bancos.

### E05-UJ-2 — Revisão, Reclassificação Mobile-First e Relatório Sob Demanda
- **Protagonista e contexto:** Bruno, no celular ao longo do dia (após uma sincronização horária) ou ao final do dia (antes ou depois do relatório das 22h), querendo validar os gastos novos capturados pelo Pluggy em menos de 2 minutos e, quando desejar, conferir imediatamente o burn-down atualizado no Telegram.
- **Ponto de partida:** Bruno abre a página web `/revisao` no navegador do celular.
- **Passos:**
  1. Bruno informa (ou reutiliza no navegador) sua chave de acesso (mesmo padrão de `/limites`) e visualiza a fila limpa apenas de lançamentos `pendentes` da fatura atual e próximas, ordenados por data, em layout legível e com alvos de toque confortáveis para celular; quando a fila está vazia, a tela informa que os próximos gastos aparecerão após a próxima sincronização horária (`E05-FR-09`, `E05-FR-10`).
  2. Cada item mostra claramente: data, cartão (Santander AA ou Itaú Azul), descrição, indicador de parcela (`2/6`, se houver), valor formatado em BRL destacando visualmente estornos (negativos) e um seletor com as 17 categorias já pré-selecionado na sugestão do Pluggy (`E05-FR-06`, `E05-FR-09`).
  3. Para cada lançamento, Bruno pode: (a) confirmar a sugestão do de-para, (b) trocar a categoria para outra das 17 e confirmar, ou (c) clicar em **Ignorar** para descartar o lançamento da fila e da conta (`E05-FR-09`, `E05-FR-10`).
  4. **Momento de valor:** Ao salvar, os itens revisados saem imediatamente da fila de pendentes, exibindo feedback claro de sucesso no celular; os confirmados ficam travados contra sobrescrita e já compõem o próximo cálculo do Telegram (`E05-FR-07`, `E05-FR-09`).
  5. **Disparo sob demanda (opcional):** Se não quiser esperar o próximo ciclo das 07h ou 22h BRT, Bruno toca no botão **"Gerar relatório no Telegram"** em `/revisao`, que envia `POST /api/reports/telegram` autenticado por `X-API-Key` (reaproveitando o mesmo motor de burn-rate sobre gastos confirmados), exibe feedback claro de envio/erro e bloqueia cliques repetidos ou envios simultâneos (`E05-FR-09`, `E05-FR-10`, `E05-FR-11`).
- **Resolução:** Fila zerada no celular em poucos toques; o relatório do Telegram reflete 100% das compras confirmadas e estornos abatidos imediatamente sob demanda ou na próxima cadência agendada (07h/22h BRT).

### Fluxos alternativos relevantes
- **Estorno de compra na fila:** Um lançamento negativo real (ex.: reembolso Booking ou 99Food) aparece destacado como crédito/estorno na página web; Bruno o confirma na categoria original (ex.: `viagem` ou `delivery`) e o valor abate automaticamente o gasto daquela categoria (`E05-FR-04`, `E05-FR-08`).
- **Falha temporária da API Pluggy em uma das varreduras:** Se o Meu Pluggy estiver fora do ar ou retornar erro de autenticação/rede, a varredura registra o erro sanitizado em log (sem vazar credenciais) e preserva integralmente os dados já persistidos no PostgreSQL; no ciclo horário (`--sync-only`), encerra com status de erro sem enviar Telegram, e no ciclo completo (07h/22h BRT) prossegue com o envio do relatório usando o último estado confirmado (`E05-FR-12`).
- **Parcela projetada substituída pela parcela real no fechamento do Santander:** Quando o Santander fecha a fatura (~dia 09–10) e o lançamento real da parcela aparece no Pluggy, o sistema substitui/concilia a projeção sem duplicar o valor na fatura atual e preservando a categoria confirmada (`E05-FR-05`).
- **Envio concorrente ou falha do Telegram no disparo sob demanda:** Se Bruno tocar novamente no botão enquanto um envio estiver em curso (ou acionar em duas abas), o botão permanece desabilitado no celular e o servidor responde `409 Conflict` preservando envio único; se o CallMeBot falhar ou recusar a entrega, o endpoint retorna `502 Bad Gateway` com mensagem amigável sem expor credenciais (`E05-FR-09`, `E05-FR-10`, `E05-FR-12`).

## Requirements

### Sincronização Pluggy e Remoção do Organizze
- **E05-FR-01 — Corte limpo do Organizze para Meu Pluggy:** O sistema pode sincronizar faturas e transações de cartão de crédito exclusivamente via API do Meu Pluggy (`/v2/transactions` com paginação por cursor e `/bills`) para os cartões Santander AA (final `7444`) e Itaú Azul (final `0185`), removendo completamente a rotina de sincronização com a API do Organizze, resultando em zero chamadas ao Organizze e apenas transações dos dois cartões monitorados ingeridas.
- **E05-FR-02 — Recorte temporal da fatura atual e futuras:** O sistema pode ingerir transações da fatura atual e futuras de ambos os cartões a partir da data de corte da migração sem importar histórico retroativo, consultando a última fatura fechada do Santander exclusivamente como referência interna para projeção de parcelas, resultando em fila de revisão limpa sem lançamentos de ciclos encerrados.
- **E05-FR-03 — Descarte automático de pagamentos e fantasmas:** O sistema pode descartar na ingestão lançamentos de pagamento de fatura (`PAGAMENTO DE FATURA` no Santander e `PAGAMENTO COM SALDO` no Itaú) e registros fantasmas do Santander (`billForecastDate` iniciando em `"0001"` e `billPostDate` nulo), resultando em nenhuma dessas transações persistida na fila ou somada no orçamento.

### Normalização, Estornos e Parcelas por Banco
- **E05-FR-04 — Normalização de sinais e estornos reais:** O sistema pode persistir compras como valores positivos em centavos e estornos/reembolsos reais como valores negativos em centavos (preservando a convenção do Pluggy), resultando em estornos identificáveis na revisão e prontos para abater o gasto da categoria.
- **E05-FR-05 — Regras de parcelas por banco (Santander AA vs. Itaú Azul):** O sistema pode (a) no Santander AA, projetar automaticamente na fatura atual as parcelas recorrentes ausentes em `PENDING` a partir da última fatura fechada onde `installmentNumber < totalInstallments`, herdando a categoria e o status confirmado da parcela anterior e reconciliando sem duplicação quando o lançamento real for postado no fechamento; e (b) no Itaú Azul, alocar a data da fatura por `billForecastDate` sem somar parcelas de meses futuros no ciclo atual e sem criar projeções duplicadas, resultando em soma de parcelas fiel ao extrato de cada banco.

### Categorização, Gate de Revisão e Burn-Rate
- **E05-FR-06 — De-para estático inicial de categorias:** O sistema pode mapear automaticamente a categoria em inglês retornada pelo Pluggy para uma das 17 categorias fixas de orçamento (usando `outros` quando não houver correspondência direta), sem aprendizado automático por estabelecimento, resultando em toda transação nova já criada com uma sugestão válida dentre as 17 categorias.
- **E05-FR-07 — Ciclo de vida e imutabilidade pós-revisão:** O sistema pode criar transações novas do Pluggy no status `pendente`, impedir que varreduras subsequentes alterem categoria ou status de transações já `confirmadas` ou `ignoradas`, e identificar univocamente cada lançamento Pluggy para evitar duplicação entre varreduras, resultando em decisões manuais do Bruno preservadas indefinidamente.
- **E05-FR-08 — Cálculo de burn-rate com gate de revisão e abatimento de estornos:** O motor de inteligência pode calcular o gasto total, gasto por categoria, saldo restante, meta diária e contadores de parcelados da fatura atual (ciclo dia 10) considerando exclusivamente transações no status `confirmada` (incluindo parcelas projetadas confirmadas), somando compras e abatendo estornos em centavos inteiros com preservação de sinal (sem `abs()`, permitindo gasto líquido negativo na categoria que amplia o saldo livre), resultando em valores consistentes no relatório do Telegram e isolados de transações pendentes, ignoradas ou legadas de webhook.

### Página Web Mobile-First de Revisão
- **E05-FR-09 — Revisão, reclassificação, descarte e relatório sob demanda na página web:** O Bruno pode, em `/revisao` otimizada para tela de celular, visualizar todas as transações `pendentes` da fatura atual e futuras (exibindo data, cartão, descrição, parcela, valor com destaque para estornos e categoria sugerida), confirmar a sugestão, trocar para qualquer uma das 17 categorias ou marcar como `ignorada`, além de acionar o botão **"Gerar relatório no Telegram"** (`POST /api/reports/telegram`, com proteção contra duplo clique na interface e feedback claro de sucesso/erro sem expor credenciais), resultando em remoção imediata da fila, inclusão dos itens confirmados no cálculo e envio instantâneo do relatório burn-down quando solicitado.
- **E05-FR-10 — Proteção de acesso na página de revisão e no disparo sob demanda:** O sistema pode exigir a chave de acesso configurada no servidor (`X-API-Key`, mesmo mecanismo de `/limites`) para autorizar a leitura da fila e qualquer operação de confirmação, reclassificação, descarte ou disparo sob demanda do relatório (`POST /api/reports/telegram`), bloqueando envios simultâneos no servidor com `HTTP 409 Conflict` e rejeitando chamadas não autenticadas com erro explícito sem expor credenciais.

### Cadência, Telegram e Resiliência
- **E05-FR-11 — Agendamento 2x/dia (07h e 22h BRT), varredura horária silenciosa (`:30`) e relatório limpo:** O sistema pode: (a) manter os 2 ciclos completos agendados às 07:00 BRT e às 22:00 BRT (`run_jobs()` — migrações, varredura Pluggy, cálculo de burn-rate e envio do relatório limpo no Telegram sem avisos de itens pendentes, removidos os horários antigos de 21:00 e 10:22 BRT); (b) executar uma **varredura horária silenciosa** no minuto `:30` de cada hora (`30 * * * *` UTC em `Dockerfile`, `run_hourly_sync()` via `--sync-only` em `src/scripts/run_cron.py`, sem colidir com 07h/22h BRT) aplicando todas as regras de ingestão (`pendente`, descartes, projeções e imutabilidade) **sem** calcular burn-rate e **sem** enviar Telegram; e (c) permitir o disparo sob demanda do mesmo relatório no Telegram pela página `/revisao` (`POST /api/reports/telegram`), resultando em fila fresca ao longo do dia, dois envios agendados previsíveis e consulta instantânea quando desejada.
- **E05-FR-12 — Resiliência e logs seguros em falhas do Pluggy:** O sistema pode tratar falhas de autenticação, expiração de consentimento, timeout ou indisponibilidade da API Meu Pluggy registrando log estruturado sem expor credenciais e preservando integralmente o estado do banco, resultando em falha segura sem perda ou corrupção de dados.

## Rules, edge cases and failure modes

```mermaid
stateDiagram-v2
    [*] --> pendente: Nova transação Pluggy (com de-para sugerido)
    pendente --> confirmada: Bruno confirma ou troca categoria na página web
    pendente --> ignorada: Bruno clica em Ignorar na página web
    confirmada --> confirmada: Re-sync Pluggy (categoria e status preservados)
    ignorada --> ignorada: Re-sync Pluggy (mantida ignorada)

    [*] --> projetada_confirmada: Santander parcela N+1 projetada (anterior confirmada)
    [*] --> projetada_pendente: Santander parcela N+1 projetada (anterior não confirmada)
    projetada_pendente --> projetada_confirmada: Bruno confirma/reclassifica na página web
    projetada_confirmada --> confirmada: Fatura fecha e parcela real chega no Pluggy (substituição sem duplicar)
```

### De-para estático inicial (Pluggy → 17 categorias fixas)

| Categoria Pluggy (exemplos observados e taxonomia padrão) | Categoria destino (17 fixas) |
| --- | --- |
| `Groceries`, `Supermarkets`, `Bakery` | `alimentacao_casa` |
| `Credit card fees`, `Bank fees`, `Late payment and overdraft costs` | `anuidade` |
| `Digital services`, `Telecommunications`, `Streaming`, `Subscriptions`, `Software` | `assinaturas` |
| `Personal care`, `Beauty`, `Cosmetics` | `beleza` |
| `Housing`, `Home improvement`, `Furniture`, `Utilities`, `Electricity`, `Water`, `Internet` | `casa` |
| `Shopping`, `Clothing`, `Electronics`, `Department stores`, `Online shopping`, `Retail` | `compras` |
| `Food delivery` | `delivery` |
| `Eating out`, `Restaurants`, `Cafes`, `Bars`, `Fast food` | `diversao-comida` |
| `Entertainment`, `Cinema`, `Events`, `Hobbies`, `Games`, `Leisure` | `diversao-lazer` |
| `Education`, `Books`, `Courses`, `Tuition` | `educacao` |
| `Sports`, `Gym`, `Fitness` | `esporte` |
| `Marketing`, `Advertising` | `marketing` |
| `Healthcare`, `Pharmacy`, `Hospital`, `Doctor`, `Dentist`, `Health insurance` | `saude` |
| `Auto insurance`, `Car insurance`, `Vehicle insurance` | `seguro_carro` |
| `Taxi and ride-hailing`, `Public transit`, `Gas stations`, `Fuel`, `Parking`, `Tolls`, `Transportation`, `Automotive` | `transp(ub+gas+vel+ccr)` |
| `Airport and airlines`, `Hotels`, `Lodging`, `Travel`, `Car rental` | `viagem` |
| Qualquer outra categoria, nula ou não mapeada (incluindo `Taxes`, `IOF`, `Transfers`, `Credit`) | `outros` |

### Casos de borda e modos de falha

| Caso / Borda | Comportamento esperado do produto |
| --- | --- |
| **Pagamento de fatura (Santander / Itaú)** | Descartado na ingestão (`PAGAMENTO DE FATURA` / `Credit card payment` no Santander; `PAGAMENTO COM SALDO` / `Transfers` no Itaú). Nunca entra na fila nem no cálculo. |
| **Registro fantasma Santander** | Descartado na ingestão quando `billForecastDate` inicia em `"0001"` e `billPostDate` é nulo. |
| **Estorno maior que gastos da categoria no mês** | O gasto líquido da categoria permanece negativo e abate normalmente o total da fatura (aumentando o saldo livre da categoria e do orçamento mensal), refletindo o crédito real na fatura. |
| **1ª fatura pós-migração — parcela projetada do Santander sem anterior confirmada** | Se a parcela anterior da última fatura fechada nunca foi revisada pelo Bruno (cenário inicial do corte), a parcela projetada nasce como `pendente` com a categoria sugerida pelo de-para; após confirmada uma vez, os ciclos seguintes herdam automaticamente categoria e status `confirmada`. |
| **Parcela projetada do Santander vs. parcela real no fechamento (~dia 09–10)** | Quando a parcela real chega vinculada à fatura fechada com mesmo cartão, estabelecimento normalizado e `installmentNumber`/`totalInstallments`, ela substitui a projeção sem duplicar o valor e mantendo a categoria já confirmada. |
| **Parcelas futuras do Itaú Azul em `PENDING`** | Alocadas pelo mês de `billForecastDate` (ex.: `LEROY MERLIN 4/4` com `billForecastDate` em `2027-01` só entra na fatura de janeiro/2027, nunca na de dezembro/2026). Nenhuma projeção artificial é criada para o Itaú. |
| **Transação muda de `PENDING` para postada em fatura fechada** | Identificada pelo ID único da transação no Pluggy; atualiza `invoice_date`/metadados de fatura sem duplicar registro e **sem alterar** categoria ou status `confirmada`/`ignorada` já escolhidos pelo Bruno. |
| **Duplo clique ou reenvio na tela web mobile** | Ação de confirmar/trocar/ignorar é idempotente: repetir a requisição para o mesmo item não duplica nem gera erro destrutivo. No botão **"Gerar relatório no Telegram"**, a interface bloqueia cliques repetidos enquanto o envio está em andamento (`disabled` + estado `"Enviando relatório..."`). |
| **Envio concorrente do relatório sob demanda (`HTTP 409`)** | `POST /api/reports/telegram` usa bloqueio em memória (`asyncio.Lock`) para impedir envios simultâneos (ex.: múltiplas abas); se já houver um disparo em andamento, retorna `409 Conflict` com mensagem clara pedindo para aguardar alguns segundos. |
| **Falha no envio sob demanda ao Telegram (`HTTP 502` / `HTTP 500`)** | Se o Telegram/CallMeBot falhar ou recusar o envio, `POST /api/reports/telegram` retorna `502 Bad Gateway` com feedback amigável; falhas inesperadas no cálculo retornam `500 Internal Server Error` e registram log com segredos redigidos, sem alterar o banco nem expor credenciais. |
| **API Pluggy indisponível, HTTP 401/429 ou consentimento Open Finance expirado** | Varredura registra erro sanitizado em log (sem credenciais) e aborta a etapa de sincronização sem apagar ou alterar transações existentes no PostgreSQL; no ciclo horário (`--sync-only`), encerra registrando `hourly_sync_run pluggy_sync_summary status=error ...` (exit code `1`, sem Telegram), e nos ciclos completos (07h/22h BRT) prossegue com o cálculo e envio do relatório no Telegram usando o último estado confirmado. |
| **Endpoint legado do Apple Wallet receber chamada acidental** | Lançamentos de origem `webhook` ficam isolados do cálculo de burn-rate deste épico (ou desativados da soma) para não duplicar transações do Pluggy enquanto a conciliação iOS estiver estacionada. |
| **Arquivo `.xls` histórico no repositório** | Usado apenas como referência de análise; não deve ser versionado no Git por conter dados financeiros pessoais. |

## Instrumentation

| Medida / Sinal | O que registra | Onde é lido e por quem | Prova qual KR |
| --- | --- | --- | --- |
| **E05-M1 — Resumo estruturado de cada varredura** | Log por execução do CRON contendo apenas contagens e segredos redigidos (sem valores individuais nem credenciais): (a) ciclos completos 07h e 22h BRT com `pluggy_sync_summary ... telegram=<ok|error>` (status, cartões processados, novas `pendente`, descartadas, parcelas projetadas Santander, reconciliadas e status do Telegram); e (b) varreduras horárias silenciosas (`:30` via `--sync-only`) com `hourly_sync_run pluggy_sync_summary ...` para acompanhar a saúde horária da ingestão. | Logs do serviço no Railway, conferidos pelo Bruno após 7 dias. | `E05-KR-2` (Confiabilidade 14/14 dos ciclos completos + saúde das varreduras horárias) |
| **E05-M2 — Auditoria de acurácia do de-para** | Persistir na transação a `categoria sugerida` original junto à `categoria final` confirmada pelo Bruno (ou registrar evento de confirmação indicando `trocada=true/false`) para permitir consulta direta da taxa de acerto após 7 dias. | Consulta simples no PostgreSQL (ou contador de resumo nos logs), conferida pelo Bruno após 7 dias. | `E05-KR-3` (Acerto do de-para inicial) |
| **E05-M3 — Conferência de fechamento por cartão** | Log/saída de diagnóstico (ou resumo por cartão no ciclo atual) com total confirmado + parcelas projetadas separado por cartão (Santander AA e Itaú Azul) e total ainda `pendente`. | Logs do Railway / consulta no PostgreSQL comparada manualmente pelo Bruno com os apps Santander e Itaú após 7 dias. | `E05-KR-1` (Precisão vs. app bancário) |

## Seams

```mermaid
sequenceDiagram
    participant Cron as Agendador (CRON)
    participant Sync as Motor de Sync Pluggy
    participant Pluggy as API Meu Pluggy
    participant DB as PostgreSQL (Railway)
    participant Web as Página Web Mobile (/revisao)
    participant Bruno as Bruno (Celular)
    participant TG as Telegram (CallMeBot)

    Note over Cron,Sync: Ciclo horário silencioso (:30 UTC · --sync-only)
    Cron->>Sync: Dispara run_hourly_sync()
    Sync->>Pluggy: Autentica e busca /accounts, /bills e /v2/transactions (cursor)
    Pluggy-->>Sync: Faturas + transações (Santander AA e Itaú Azul)
    Sync->>DB: Descarta pagamentos/fantasmas, projeta Santander, grava novas como PENDENTE
    Note over Sync: Registra hourly_sync_run (sem burn-rate nem Telegram)

    Note over Cron,TG: Ciclo completo agendado (07h / 22h BRT)
    Cron->>Sync: Dispara run_jobs()
    Sync->>Pluggy: Sincroniza faturas + transações
    Pluggy-->>Sync: Atualizações mais recentes
    Sync->>DB: Aplica regras de ingestão + lê CONFIRMADAS da fatura atual + limites
    Sync->>TG: Envia relatório Burn-Down (sem aviso de pendências)
    TG-->>Bruno: Notificação às 07h e 22h BRT

    Note over Bruno,TG: Revisão mobile-first e relatório sob demanda
    Bruno->>Web: Abre /revisao no celular (com X-API-Key)
    Web->>DB: Lista transações PENDENTES (fatura atual e próximas)
    Web-->>Bruno: Cards mobile-first com categoria sugerida
    Bruno->>Web: Confirma, troca categoria ou Ignora
    Web->>DB: Atualiza status (CONFIRMADA / IGNORADA) e trava categoria
    Bruno->>Web: Toca em "Gerar relatório no Telegram" (opcional)
    Web->>DB: POST /api/reports/telegram (X-API-Key + asyncio.Lock) lê CONFIRMADAS + limites
    Web->>TG: Envia relatório Burn-Down sob demanda
    TG-->>Bruno: Relatório imediato no Telegram
    Web-->>Bruno: Feedback de sucesso (ou 409/502 em concorrência/falha)
```

| Integração / Fronteira | O que este épico precisa ou oferece | Responsável | Comportamento se indisponível |
| --- | --- | --- | --- |
| **API Meu Pluggy (`api.pluggy.ai`)** | Consome autenticação, contas de crédito, faturas (`/bills`) e transações paginadas por cursor (`/v2/transactions`) dos dois cartões nas varreduras horárias silenciosas (`:30`) e nos ciclos completos (07h/22h BRT). | Pluggy / Open Finance dos bancos | Registra erro sanitizado em log, mantém estado atual no PostgreSQL intacto e tenta novamente na próxima varredura agendada. |
| **Telegram / CallMeBot** | Entrega da mensagem textual de burn-down nos ciclos agendados das 07h e 22h BRT e sob demanda via `POST /api/reports/telegram` em `/revisao` (contrato da mensagem inalterado). | Serviço externo CallMeBot | Nos ciclos agendados, falha registrada em log sem expor credenciais mantendo dados salvos no banco; no disparo sob demanda, retorna `HTTP 502 Bad Gateway` com feedback amigável (e `HTTP 409 Conflict` em envios concorrentes). |
| **PostgreSQL (Railway)** | Persistência das transações Pluggy, status de revisão (`pendente`/`confirmada`/`ignorada`), categoria sugerida vs. confirmada e limites das 17 categorias. | Infraestrutura Railway (Bruno) | Operações de sync e revisão falham de forma explícita sem gravar estado parcial; limites continuam com fallback interno para leitura. |
| **Página `/limites` existente** | Compartilha o conjunto fixo de 17 categorias e o mesmo mecanismo de autenticação por chave (`X-API-Key`). | Aplicação atual (`rel_gastos_organizze`) | Independente da disponibilidade do Pluggy; permanece operando normalmente. |
| **Webhook Apple Wallet (`/api/webhooks/transactions`)** | Estacionado fora deste épico; seus registros não interferem na soma Pluggy até futura reintegração. | Aplicação atual (pausado no fluxo) | Sem impacto no épico E05. |

## Changes to the parent

Alterações acordadas com o Bruno e **aplicadas inline em `2026-12-03`** no [PRD pai](../prd-v1/prd-v1.md) (`version: v1.1`):

1. **Fonte de sincronização (`FR-02` / `R2`):** Substituição da API v2 do Organizze pela API pessoal do Meu Pluggy (`/bills` e `/v2/transactions`) com remoção completa da integração Organizze (assinatura encerrada).
2. **Captura e conciliação Apple Wallet (`FR-01`, `FR-03`, `FR-04` / `R1`, `R3`, `R4`):** Registrado como estacionado e temporariamente substituído pela varredura 2x/dia do Pluggy, a ser revisitado em épico futuro (`E05-OQ-1`).
3. **Regras de negócio (`Seção 8` do PRD pai e `NFR-05`):**
   - Atualizada convenção de sinais (Pluggy: compras `+`, estornos `-`) e aposentado o filtro manual `"ignorar"` em favor de descarte automático de pagamentos/fantasmas + abatimento real de estornos + gate de revisão manual mobile-first (`pendente` / `confirmada` / `ignorada`).
   - Adicionadas regras específicas por banco para parcelas (`PENDING` com projeção automática no Santander AA; alocação por `billForecastDate` sem duplicação no Itaú Azul).
   - Atualizados horários de entrega do relatório no Telegram para **07:00 BRT e 22:00 BRT** sem alertas de pendências.
4. **Evolução aplicada inline em `2026-12-06` (`version: v1.2` do PRD pai — PR #31):**
   - **Sincronização Pluggy horária silenciosa (`FR-02`, `Seção 8`):** adicionada varredura no minuto `:30` de cada hora (`--sync-only` / `run_hourly_sync()`), mantendo a fila de `/revisao` atualizada ao longo do dia sem calcular burn-rate nem enviar Telegram.
   - **Disparo sob demanda do relatório no Telegram (`FR-07`, `Seção 3.2`, `Seção 8`):** adicionado botão **"Gerar relatório no Telegram"** em `/revisao` (`POST /api/reports/telegram` protegido por `X-API-Key` e bloqueio de concorrência), preservando os dois envios agendados às **07:00 BRT e 22:00 BRT**.
5. **Pendência de árvore de tickets:** O ticket da [iniciativa](../initiative-rel-gastos-organizze.md) ainda precisa ser sincronizado pela Sofia (`bmad-agent-po`) ao adotar este Epic PRD e criar o épico `E05` na árvore de tickets.

## Chunky story slice map

Fatiamento proposto em **3 stories coesas de ponta a ponta** (sem stories horizontais de "setup" ou "go-live" isoladas):

1. **E05-S1 — Ingestão Pluggy por banco, corte do Organizze e parcelas automáticas**
   - *Resultado:* Substitui a sincronização do Organizze pelo conector do Meu Pluggy para Santander AA e Itaú Azul (fatura atual e futuras), aplicando descarte de pagamentos/fantasmas, normalização de sinais, projeção/reconciliação de parcelas do Santander, alocação por `billForecastDate` no Itaú, de-para estático para as 17 categorias, persistência com status `pendente`/imutabilidade pós-revisão e logs estruturados seguros.
   - *Jornadas cobertas:* `E05-UJ-1` (passos 1–3) + fluxo alternativo de falha do Pluggy e reconciliação de parcela projetada.
2. **E05-S2 — Página web mobile-first de revisão, reclassificação e descarte**
   - *Resultado:* Entrega a página web otimizada para celular protegida pela chave de acesso, permitindo ao Bruno visualizar a fila de transações `pendentes` (com destaque de estornos e sugestão pré-selecionada do de-para), confirmar, reclassificar entre as 17 categorias ou ignorar cada item, registrando categoria sugerida vs. confirmada para medir a acurácia do de-para.
   - *Jornadas cobertas:* `E05-UJ-2` (passos 1–4) + fluxo alternativo de estorno na fila.
3. **E05-S3 — Motor de burn-rate com gate de revisão, abatimento de estornos e cadência 07h/22h**
   - *Resultado:* Atualiza o motor de inteligência financeira para somar apenas transações `confirmadas` (incluindo parcelas projetadas confirmadas) com abatimento de estornos em centavos e isolamento de registros legados de webhook, ajusta o agendamento para 07:00 e 22:00 BRT (removendo 21:00 e 10:22) mantendo o relatório limpo no Telegram, e adiciona os logs de conferência por cartão.
   - *Jornadas cobertas:* `E05-UJ-1` (passos 4–5).

### Matriz de 100% de cobertura (FRs e Instrumentação)

| Requisito / Medida | Handle | Story dona |
| --- | --- | --- |
| `E05-FR-01` | Corte limpo do Organizze para Meu Pluggy | `E05-S1` |
| `E05-FR-02` | Recorte temporal da fatura atual e futuras | `E05-S1` |
| `E05-FR-03` | Descarte automático de pagamentos e fantasmas | `E05-S1` |
| `E05-FR-04` | Normalização de sinais e estornos reais | `E05-S1` |
| `E05-FR-05` | Regras de parcelas por banco (Santander AA vs. Itaú Azul) | `E05-S1` |
| `E05-FR-06` | De-para estático inicial de categorias | `E05-S1` |
| `E05-FR-07` | Ciclo de vida e imutabilidade pós-revisão | `E05-S1` |
| `E05-FR-08` | Cálculo de burn-rate com gate de revisão e abatimento de estornos | `E05-S3` |
| `E05-FR-09` | Revisão, reclassificação e descarte na página web | `E05-S2` |
| `E05-FR-10` | Proteção de acesso na página de revisão | `E05-S2` |
| `E05-FR-11` | Agendamento 2x/dia (07h e 22h BRT) e relatório limpo | `E05-S3` |
| `E05-FR-12` | Resiliência e logs seguros em falhas do Pluggy | `E05-S1` |
| `E05-M1` | Resumo estruturado de cada varredura | `E05-S1` |
| `E05-M2` | Auditoria de acurácia do de-para | `E05-S2` |
| `E05-M3` | Conferência de fechamento por cartão | `E05-S3` |

## Open questions

- **E05-OQ-1 — Reativação da captura Apple Wallet com Pluggy** *(Dono: Bruno · Quando: épico futuro · Bloqueia: nenhum FR do E05)* — Estacionado para futuro épico (`Apple Wallet + Pluggy`): definir se o atalho iOS volta a capturar gastos em tempo real e como conciliará com transações `PENDING` e `billId` do Meu Pluggy.
- **E05-OQ-2 — Renovação de consentimento Open Finance no Meu Pluggy** *(Dono: Bruno · Quando: pós-go-live / operação · Bloqueia: nenhum FR do E05)* — Conexões Open Finance têm validade periódica nos bancos; avaliar futuramente se vale criar alerta específico no Telegram quando um `itemId` retornar erro de consentimento expirado (no E05 fica apenas registrado em log seguro via `E05-FR-12`).
- **E05-OQ-3 — Remoção/exclusão do `.xls` do controle de versão** *(Dono: Bruno · Quando: antes do próximo commit · Bloqueia: nenhum FR do E05)* — Garantir que `movimentacoes_bruno_20240201_20261231.xls` permaneça fora do Git (via `.gitignore` ou remoção local após consulta) para não expor dados financeiros pessoais no repositório.
