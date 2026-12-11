---
title: "Epic PRD — Virada de Ciclo, Visão Dupla e Resiliência Pluggy"
template: prd-epic
version: 1.0.0
status: final
created: "2026-12-11"
updated: "2026-12-11"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md
  - src/app/services/sync_service.py
  - src/app/services/pluggy_client.py
  - src/app/services/intel_service.py
  - src/app/services/notify_service.py
  - src/app/services/report_service.py
  - src/app/api/reviews.py
  - src/app/api/reports.py
  - src/app/api/web_shell.py
  - src/app/main.py
  - src/scripts/run_cron.py
  - AGENTS.md
---

# Epic PRD — Virada de Ciclo, Visão Dupla e Resiliência Pluggy

## Table of Contents

- [Context](#context) — evidências reais da virada de 11/12/2026, objetivo, escopo, metas por banda e invariantes do épico E07
- [Journeys and flows](#journeys-and-flows) — visão dupla nos dias 9–10, virada resiliente nos dias 11–13 e saúde Open Finance
- [Requirements](#requirements) — requisitos funcionais testáveis (`E07-FR-01` a `E07-FR-10`)
- [Rules, edge cases and failure modes](#rules-edge-cases-and-failure-modes) — regras de corte real, projeção antecipada, compactação Telegram e falhas
- [Instrumentation](#instrumentation) — telemetria segura e verificação das metas pós-go-live
- [Seams](#seams) — fronteiras com `pluggy_client`, `sync_service`, `intel_service`, `notify_service`, `report_service`, `/revisao` e cron
- [Changes to the parent](#changes-to-the-parent) — impactos recomendados no PRD pai e na iniciativa
- [Chunky story slice map](#chunky-story-slice-map) — fatiamento vertical por jornada e matriz 100% de cobertura
- [Open questions](#open-questions) — decisões de desenho técnico, encerramento de `E05-OQ-2`/`E06-OQ-1` e itens estacionados

## Context

- **Documento pai:** [PRD — Co-Piloto Financeiro Organizze](../prd-v1/prd-v1.md) (`v1.2`, requisitos herdados de burn-rate `FR-05`/`FR-07`, persistência em PostgreSQL `FR-08`/`FR-09` e segurança `NFR-01` a `NFR-07`) e [Iniciativa rel_gastos_organizze](../initiative-rel-gastos-organizze.md).
- **Base operacional anterior (`E05` e `E06`):** [Epic PRD — Migração Organizze para Meu Pluggy](../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md) (`v1.2.0`), [Prototype Plan — Validação da API do Meu Pluggy](../prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md) (`veredito: proven`) e [Epic PRD — Consulta e Edição Retroativa de Transações](../prd-epic-historico-transacoes/prd-epic-historico-transacoes.md) (`v1.0.0`, que estacionou `E06-OQ-1` como prioridade imediata do `E07`).
- **Problemas reais observados em produção na virada de 11/12/2026:**
  1. **Descompasso entre corte real do Santander AA e virada oficial do ciclo:** Embora o ciclo oficial vire no **dia 11** em BRT (`day <= 10` = mês atual; `day >= 11` = mês seguinte), na prática apenas compras até o fim do **dia 8** entram na fatura do mês corrente do Santander AA; compras feitas a partir do **dia 9** entram na fatura seguinte. Hoje, `sync_service.py` aloca todo `PENDING` do Santander ao `card_open_month`, jogando compras dos dias 9–10 na fatura errada, e o relatório do Telegram nos dias 9 e 10 não mostra a próxima fatura que já começou a rodar.
  2. **Atraso no fechamento de `/bills` e bugs na virada:** Em 11/12/2026, quando a fatura recém-fechada do Santander atrasou 1–3 dias na API Pluggy, `sync_service.py` não projetou antecipadamente as parcelas recorrentes para o novo ciclo; além disso, a linha `bill_month < current_cycle_month` (`skipped_historical`) descarta a fatura recém-fechada do ciclo imediatamente anterior (`prev_cycle_month`) quando ela chega nos dias 11–13 (impedindo a promoção in-place de projeções e a correção oficial de `invoice_date`), e o fallback de `_find_previous_confirmed_installment` exigia `external_id IS NULL`, quebrando a herança de confirmação de compras `1/T` cujo `external_id` mudou de `PENDING` para `POSTED` na Pluggy.
  3. **Cegueira sobre expiração/atraso de conectores Open Finance (`E05-OQ-2`):** O sistema não inspecionava `GET /items/{itemId}` (`status`, `executionStatus`, `lastUpdatedAt`), deixando Bruno sem aviso proativo caso o Santander AA ou o Itaú Azul entrassem em `LOGIN_ERROR`, `WAITING_USER_INPUT`, `OUTDATED` ou ficassem > 24h sem atualizar.
  4. **Vazamento de credencial e relatório nos logs HTTP do Railway:** Com `httpx` operando em nível `INFO`, cada chamada ao CallMeBot gravou nos logs do Railway a URL completa contendo `CALLMEBOT_USER` e o texto integral do relatório financeiro com todos os valores, violando `AGENTS.md`, `NFR-05` e `NFR-06`.
- **Objetivo do épico (`E07`):** Blindar a virada mensal do ciclo financeiro e a operação contínua do Meu Pluggy, entregando: (1) alocação realista de `PENDING` no Santander AA pelo corte do **dia 8 em BRT** com prevalência automática da verdade oficial de `/bills` no fechamento (incluindo janela de reconciliação para `prev_cycle_month`); (2) **projeção antecipada e resiliente** de parcelas recorrentes do Santander AA a partir do dia 9 ou quando `/bills` atrasar, com deduplicação forte e herança corrigida de confirmação; (3) **visão dupla empilhada em 1 única mensagem resumida no Telegram** nos dias **9 e 10 em BRT** (ciclos 07h/22h BRT e disparo sob demanda, respeitando o limite de URL do CallMeBot e preservando 100% do formato único nos demais dias) acompanhada do **selo de fatura (`Fat. YYYY-MM`)** nos cards pendentes em `/revisao`; (4) **monitoramento proativo de saúde dos itens Pluggy** (`GET /items/{itemId}`) com alerta conciso no Telegram apenas nos ciclos 07h/22h e sob demanda; e (5) **higiene estrita de logs HTTP** rebaixando `httpx`/`httpcore` para `WARNING` em `main.py` e `run_cron.py`.
- **Fora de escopo neste épico:**
  - Alterar a regra de alocação do **Itaú Azul** (`billForecastDate` em `PENDING` já aponta corretamente a fatura atual/futura e permanece intocada, sem projeção artificial).
  - Alterar o formato ou conteúdo do relatório do Telegram nos dias `1–8` e `11–31` em BRT (salvo eventual aviso conciso de saúde Pluggy quando houver degradação real).
  - Enviar múltiplas mensagens separadas no Telegram nos dias 9–10 (decisão fechada pelo Bruno: **1 única mensagem resumida empilhada**).
  - Alterar a tela `/transacoes` (que já exibe o selo `Fat. YYYY-MM`) ou a tela `/limites`.
  - Disparar qualquer mensagem no Telegram durante o job horário silencioso do minuto `:30` (`--sync-only`).
  - Reativação do webhook Apple Wallet / iOS Shortcuts (`E05-OQ-1`), carga retroativa de faturas mais antigas que `prev_cycle_month`, conta corrente, débito, PIX ou multiusuário.
- **Metas de sucesso (medidas no primeiro ciclo completo de virada — dias 8 a 15 após ir ao ar):**

| Key Result | Passável | Bom | Excelente | Como medir em produção |
| --- | --- | --- | --- | --- |
| **E07-KR-1 — Precisão contábil na janela de virada (dias 8–13)** | ≤ 1 ajuste manual e diferença ≤ R$ 50,00 vs. bancos | 0 parcelas duplicadas, 0 compras em fatura errada após `/bills` e diferença ≤ R$ 1,00 | 0 duplicidades, 100% de reconciliação automática pós-`/bills` e diferença = R$ 0,00 | Conferir `pluggy_sync_summary` e `cycle_reconciliation` (`E07-M1`) contra os apps Santander AA e Itaú Azul entre os dias 8 e 13 do ciclo. |
| **E07-KR-2 — Entrega confiável da visão dupla nos dias 9 e 10** | ≥ 3/4 ciclos agendados entregues sem HTTP 414 | 4/4 ciclos agendados (07h/22h BRT) + sob demanda entregues em 1 mensagem empilhada sem truncamento | 4/4 agendados + sob demanda entregues com folga de URL e 0 regressões nos dias 1–8 e 11–31 | Verificar nos logs `telegram_report_dispatch` (`E07-M2`) que `mode=dual` teve `status=ok`, URL dentro do teto seguro e legibilidade confirmada pelo Bruno no Telegram. |
| **E07-KR-3 — Detecção proativa da saúde Open Finance** | ≥ 95% das varreduras registrando `pluggy_item_health` | 100% das varreduras registrando `pluggy_item_health` seguro e 100% das falhas/>24h sinalizadas no Telegram | 100% de cobertura com 0 falsos positivos e 0 envios indevidos no job `:30` | Auditar eventos `pluggy_item_health` (`E07-M3`) nos logs do Railway e validar alerta no relatório Telegram em cenário real ou simulado de erro/atraso > 24h. |
| **E07-KR-4 — Zero vazamento em logs HTTP** | 0 ocorrências de `CALLMEBOT_USER` em logs | 0 ocorrências de `CALLMEBOT_USER`, `itemId` e credenciais Pluggy | 0 ocorrências de credenciais e 0 linhas `INFO` de `httpx`/`httpcore` expondo texto ou valores do relatório | Inspecionar logs completos do serviço web e do CRON no Railway (`E07-M4`) após 1 semana em produção. |

- **Invariantes que regem este épico:**
  - **E07-INV-1 — Sigilo absoluto de credenciais e privacidade financeira em logs:** Nenhuma credencial (`CALLMEBOT_USER`, `PLUGGY_*`, `WEBHOOK_API_KEY`, `DATABASE_URL`), `itemId` nem texto/valores financeiros do relatório podem aparecer em logs ou respostas HTTP (herdado de [NFR-05](../prd-v1/prd-v1.md#5-requisitos-não-funcionais-nfrs), `NFR-06` e `E05-INV-1`), exigindo `httpx`/`httpcore` em `WARNING` e redação defensiva.
  - **E07-INV-2 — Aritmética em centavos inteiros assinados:** Todo valor monetário continua armazenado e somado em centavos inteiros (`amount_cents`), sem floats e sem `abs()`; estornos permanecem negativos (`< 0`) abatendo categoria e total em ambas as faturas da visão dupla.
  - **E07-INV-3 — Imutabilidade pós-revisão:** Re-syncs, projeções antecipadas, promoção in-place e reconciliação de `billId` oficial nunca sobrescrevem `category_name`, `suggested_category`, `review_status` ou `reviewed_at` de transações `confirmada` ou `ignorada` (apenas corrigem `invoice_date` oficial quando a fatura fecha).
  - **E07-INV-4 — Silêncio estrito do job horário (`:30` / `--sync-only`):** A varredura horária silenciosa continua proibida de calcular burn-rate ou disparar Telegram — inclusive quando detectar degradação na saúde dos itens Pluggy (apenas registra `pluggy_item_health`).
  - **E07-INV-5 — Isolamento de escopo e zero regressão:** Apenas `santander_aa` e `itau_azul` via Meu Pluggy entram no pipeline; `source="webhook"` permanece isolado; categorias restritas às 17 chaves exatas de `FALLBACK_LIMITS`; Itaú Azul mantém alocação por `billForecastDate` sem projeção artificial; e dias `1–8` e `11–31` em BRT mantêm integralmente o formato de fatura única no Telegram.

## Journeys and flows

```mermaid
flowchart TD
    A["Varredura Pluggy (:30 silenciosa ou 07h/22h BRT)"] --> B["GET /items/itemId (saúde Santander AA e Itaú Azul)"]
    B --> C["Registra log seguro pluggy_item_health (falha não derruba sync)"]
    C --> D["Busca /accounts, /bills e /v2/transactions"]
    D --> E{"Transação tem billId oficial?"}
    E -- Sim --> F{"bill_month >= prev_cycle_month?"}
    F -- Não --> G["Descarta como skipped_historical"]
    F -- Sim --> H["billId oficial vence: promove projeção in-place e corrige invoice_date (preserva revisão)"]
    E -- "Não (PENDING)" --> I{"Cartão?"}
    I -- "Itaú Azul" --> J["Mantém billForecastDate >= card_open_month"]
    I -- "Santander AA" --> K["Corte real BRT: dia <= 8 mês atual; dia >= 9 mês seguinte (>= card_open_month)"]
    H --> L{"Santander: dia >= 9 BRT ou card_open_month < target_month?"}
    K --> L
    J --> M{"Modo --sync-only (:30)?"}
    L -- Sim --> N["Projeta parcelas N+1/T antecipadas (dedup forte + herança corrigida)"]
    L -- Não --> M
    N --> M
    M -- Sim --> Z["Encerra silencioso com hourly_sync_run (zero Telegram)"]
    M -- "Não (07h/22h BRT ou POST /api/reports/telegram)" --> O{"Dia 9 ou 10 em BRT?"}
    O -- "Sim (dias 9-10)" --> P["Monta 1 mensagem resumida empilhada (Bloco 1 Fatura Atual + Bloco 2 Próxima Fatura)"]
    O -- "Não (dias 1-8 e 11-31)" --> Q["Monta relatório padrão de fatura única (sem regressão)"]
    P --> R{"Algum cartão com erro ou > 24h sem atualizar?"}
    Q --> R
    R -- Sim --> S["Anexa aviso conciso de saúde Pluggy respeitando teto de URL CallMeBot"]
    R -- Não --> T["Valida teto de URL CallMeBot e envia via httpx (logger WARNING)"]
    S --> T
```

### E07-UJ-1 — Janela de Virada nos Dias 9 e 10: Revisão com Selo de Fatura e Visão Dupla no Telegram
- **Protagonista e contexto:** Bruno, nos dias **9 e 10** de cada mês (em BRT), quando a fatura atual está fechando (compras feitas até o fim do dia 8) mas suas compras do dia 9 em diante e as parcelas recorrentes do próximo mês já começaram a compor a próxima fatura.
- **Ponto de partida:** Bruno realiza compras no Santander AA ou Itaú Azul no dia 9/10, abre `/revisao` no celular após a varredura horária (`:30`) e lê o relatório do Telegram às 07h/22h BRT (ou toca em **"Gerar relatório no Telegram"**).
- **Passos:**
  1. Na varredura do Meu Pluggy, compras `PENDING` do Santander AA com data BRT `>= dia 9` são alocadas automaticamente na **próxima fatura** (enquanto compras feitas até o dia 8 ficam na fatura atual); no Itaú Azul, `billForecastDate` segue definindo a fatura; e as parcelas recorrentes `N+1/T` do Santander AA para o próximo ciclo já são projetadas antecipadamente herdando categoria e confirmação das parcelas do ciclo atual (`E07-FR-01`, `E07-FR-03`, `E07-FR-04`).
  2. Ao abrir `/revisao` no celular, cada card pendente exibe claramente o selo **`Fat. YYYY-MM`** ao lado do cartão e da data, permitindo ao Bruno identificar na hora se uma compra dos dias 9–10 entrou na fatura que está fechando ou na próxima fatura, e confirmar/reclassificar normalmente (`E07-FR-07`).
  3. Às 07h/22h BRT — ou imediatamente ao tocar em **"Gerar relatório no Telegram"** (`POST /api/reports/telegram`) — o sistema detecta que a data corrente em BRT é dia **9** ou **10** e monta **1 única mensagem resumida empilhada** dentro do limite seguro de URL do CallMeBot (`E07-FR-05`, `E07-FR-06`):
     - **Bloco 1 — Fatura Atual (fechando):** competência (`MM/YYYY`), total gasto confirmado, saldo restante e visão resumida das categorias relevantes/estouradas.
     - **Bloco 2 — Próxima Fatura (em andamento):** competência seguinte (`MM/YYYY`), total já comprometido (compras desde o dia 9 + parcelas projetadas/futuras confirmadas), saldo restante, meta diária, contagem de parcelados/última parcela e resumo por categoria.
  4. **Momento de valor:** Em uma única leitura no Telegram (sem duas mensagens separadas e sem erro HTTP 414), Bruno fecha o acompanhamento do mês corrente e já enxerga com realismo quanto da próxima fatura nasceu comprometido pelas parcelas e pelos gastos iniciados no dia 9.
- **Resolução:** Transição suave entre ciclos sem ponto cego nos dias 9 e 10 e sem poluir `/revisao` com ambiguidade de competência.

### E07-UJ-2 — Virada Resiliente do Ciclo (Dias 11–13): Atraso de `/bills` e Reconciliação pela Verdade Oficial
- **Protagonista e contexto:** Bruno, nos dias **11 a 13** em BRT, quando o ciclo oficial já virou para o mês seguinte (`day >= 11`), mas a fatura fechada do Santander AA ainda demora 1–3 dias para aparecer em `GET /bills` na API Pluggy (como ocorreu em 11/12/2026).
- **Ponto de partida:** Varreduras horárias (`:30`) e ciclos 07h/22h BRT executados entre os dias 11 e 13.
- **Passos:**
  1. Enquanto `/bills` da fatura anterior ainda não chegou (`card_open_month < current_cycle_month`), o sistema continua projetando as parcelas recorrentes `N+1/T` do Santander AA para `current_cycle_month` a partir das parcelas ativas do ciclo anterior já registradas no PostgreSQL/Pluggy, herdando corretamente categoria e status `confirmada` mesmo quando a parcela anterior teve mudança de `external_id` entre `PENDING` e `POSTED` (`E07-FR-03`, `E07-FR-04`).
  2. Quando a fatura recém-fechada (`prev_cycle_month`) finalmente chega em `/bills` nos dias 11–13, o motor **não** a descarta como `skipped_historical`: ele reconcilia suas transações oficiais contra o banco, promovendo projeções in-place sem duplicar e corrigindo automaticamente `invoice_date` de eventuais compras de fronteira (ex.: compra de dia 8 à noite alocada no mês seguinte ou dia 9 de manhã alocada no mês atual) para a competência oficial do banco, preservando integralmente `category_name`, `suggested_category`, `review_status` e `reviewed_at` (`E07-FR-02`).
  3. Quando a mesma execução gera projeções a partir da fatura fechada recém-chegada, a deduplicação forte por `(card_key, installment, total_installments, invoice_month, merchant_key, amount)` reconhece imediatamente as projeções antecipadas já criadas desde o dia 9 e evita qualquer duplicidade (`E07-FR-03`).
  4. **Momento de valor:** Mesmo com atraso de 1–3 dias no Open Finance do Santander, o relatório do dia 11 já reflete integralmente as parcelas recorrentes do novo mês, e quando a fatura fecha os números batem no centavo com o app do banco sem nenhuma correção manual.
- **Resolução:** Virada de ciclo autônoma, idempotente e resistente a atrasos do conector bancário.

### E07-UJ-3 — Monitoramento Proativo de Saúde Open Finance e Operação com Logs Limpos
- **Protagonista e contexto:** Bruno, operando o sistema continuamente no Railway e dependente de consentimentos Open Finance que expiram periodicamente nos bancos, além de consultar logs de operação no Railway sem risco de expor credenciais ou valores pessoais.
- **Ponto de partida:** Execução das varreduras Pluggy (`:30` e 07h/22h BRT) e envios ao Telegram.
- **Passos:**
  1. Em cada varredura, o motor consulta `GET /items/{itemId}` para `Santander AA` e `Itaú Azul`, avaliando `status`, `executionStatus` e `lastUpdatedAt`, e registra o evento seguro `pluggy_item_health` (sem credenciais nem `itemId`) (`E07-FR-08`).
  2. Se algum cartão estiver com status degradado (ex.: `LOGIN_ERROR`, `WAITING_USER_INPUT`, `OUTDATED`, `ERROR`, consentimento expirado) ou com `lastUpdatedAt` há mais de **24 horas**, o job horário `:30` apenas registra o log (mantendo silêncio absoluto no Telegram), enquanto o próximo relatório agendado (07h/22h BRT) ou sob demanda (`POST /api/reports/telegram`) anexa um **aviso conciso de alerta de sincronização** indicando qual cartão requer reconexão/verificação no Meu Pluggy (`E07-FR-09`).
  3. Em paralelo, tanto a aplicação web (`main.py`) quanto o agendador (`run_cron.py`) operam com os loggers `httpx` e `httpcore` rebaixados para `WARNING`, garantindo que chamadas GET ao CallMeBot ou à API Pluggy nunca imprimam URLs com `CALLMEBOT_USER`, tokens ou o texto completo do relatório nos logs do Railway (`E07-FR-10`).
  4. **Momento de valor:** Bruno descobre no próprio Telegram no mesmo dia se um consentimento Open Finance expirou — antes de acumular dias sem sincronização — enquanto os logs do Railway permanecem limpos e aderentes a `NFR-05`/`NFR-06`.
- **Resolução:** Operação proativa contra falhas silenciosas de Open Finance com sigilo total preservado.

### Fluxos alternativos relevantes
- **Compra de fronteira no dia 8 à noite / dia 9 de manhã (Santander AA):** Suponha uma compra feita no dia 8 às 23h50 BRT (02h50 UTC do dia 9). Como a regra usa explicitamente a **data da compra em BRT (`UTC-3`)**, ela é alocada inicialmente na fatura do mês atual (dia 8 BRT). Caso o Santander acabe lançando-a na fatura seguinte (ou vice-versa para uma compra de dia 9 de manhã), assim que `billId` oficial chega no fechamento, o `invoice_date` é corrigido automaticamente mantendo a categoria e o status revisados pelo Bruno (`E07-FR-01`, `E07-FR-02`).
- **Virada de ano (dezembro → janeiro):** Compras feitas em 09/12 ou 10/12 em BRT avançam corretamente para `YYYY+1-01`; projeções antecipadas de dezembro miram janeiro do ano seguinte; e em 11/01–13/01, `prev_cycle_month` resolve corretamente para `YYYY-1-12` (`E07-FR-01`, `E07-FR-02`, `E07-FR-03`).
- **Indisponibilidade pontual de `GET /items/{itemId}`:** Se a consulta de saúde do item retornar timeout, 5xx ou erro de rede, o motor registra warning sanitizado (sem `itemId`/segredos) e prossegue normalmente com `/accounts`, `/bills`, `/v2/transactions` e envio do relatório Telegram (`E07-FR-08`).
- **Modo duplo nos dias 9–10 com todas as 17 categorias ativas + alerta de saúde Pluggy:** O formatador aplica a visão resumida planejada (exibindo categorias relevantes/estouradas no Bloco 1 e resumo enxuto no Bloco 2, com fallback progressivo de compactação) garantindo que a URL GET final ao CallMeBot (já codificada com `urllib.parse.quote`) permaneça com folga abaixo do teto seguro sem erro `414 URI Too Long` (`E07-FR-05`, `E07-FR-06`, `E07-FR-09`).
- **Fatura seguinte ainda zerada nos dias 9–10:** Se nos dias 9–10 ainda não houver compras confirmadas nem parcelas projetadas confirmadas para a próxima fatura, o Bloco 2 ainda é exibido mostrando `R$ 0,00` comprometido, saldo restante igual ao orçamento total e meta diária inicial, dando transparência de que a próxima fatura está limpa (`E07-FR-05`).
- **Faturas históricas mais antigas que `prev_cycle_month`:** Permanecem estritamente descartadas como `skipped_historical`, garantindo que nenhum histórico antigo seja reimportado (`E07-FR-02`).

## Requirements

### Corte Real do Cartão, Reconciliação de Fechamento e Projeção Resiliente (Santander AA)
- **E07-FR-01 — Alocação de `PENDING` do Santander AA pelo corte real do dia 8 em BRT:** O sistema pode alocar `invoice_date` de transações `PENDING` (`billId == null`) do cartão **Santander AA** com base na **data da compra convertida para BRT (`UTC-3`)** — compras com dia `<= 8` entram na fatura do mesmo mês e compras com dia `>= 9` entram na fatura do mês seguinte, respeitando sempre o piso `>= card_open_month` para não retroceder lançamentos para faturas já fechadas — preservando intocada a alocação do **Itaú Azul** via `billForecastDate`, resultando em compras de fronteira alocadas na fatura real já no momento da captura.
- **E07-FR-02 — Verdade oficial de `/bills` no fechamento e janela de reconciliação de `prev_cycle_month`:** O sistema pode garantir que, sempre que uma transação possuir `billId != null` vinculado a `/bills`, a competência oficial do banco prevaleça e corrija automaticamente `invoice_date` (sem nunca sobrescrever `category_name`, `suggested_category`, `review_status` ou `reviewed_at` de itens `confirmada`/`ignorada`), estendendo o recorte de processamento de faturas fechadas para aceitar a fatura imediatamente anterior ao ciclo atual (`prev_cycle_month`, permitindo promoção in-place de projeções e correção de `invoice_date` nos dias 11–13 quando `/bills` fecha) enquanto mantém descartadas como `skipped_historical` todas as faturas anteriores a `prev_cycle_month`, resultando em fechamento fiel ao extrato sem reimportar histórico antigo.
- **E07-FR-03 — Projeção antecipada e resiliente de parcelas recorrentes do Santander AA com deduplicação forte:** O sistema pode projetar automaticamente as parcelas recorrentes `N+1/T` (`1 <= N < T`) do **Santander AA** para o ciclo seguinte a partir do **dia 9 em BRT** (para compor a próxima fatura nos dias 9–10) e sempre que `card_open_month < target_month` (cobrindo atrasos de 1–3 dias de `/bills` após o dia 10), utilizando como base as parcelas ativas do ciclo atual já conhecidas no PostgreSQL/Pluggy quando o `/bills` fechado ainda não estiver disponível e aplicando **deduplicação forte** por `(card_key, installment, total_installments, invoice_month, merchant_key, amount)` (com tolerância de centavos por arredondamento) tanto entre projeções antecipadas e projeções pós-`/bills` quanto frente a parcelas reais já postadas, resultando em zero lacunas na virada e zero duplicações quando `/bills` chegar.
- **E07-FR-04 — Herança resiliente de categoria e confirmação na parcela anterior do Santander AA:** O sistema pode localizar a parcela anterior confirmada (`N/T`) para herança de `category_name`, `suggested_category` e `review_status == "confirmada"` em projeções do Santander AA primeiro por `external_id` e, em fallback, por `(card_key, prev_installment, total_installments, review_status == "confirmada", merchant_key, amount_compatible)` **sem exigir `external_id IS NULL`**, resultando em herança automática preservada mesmo quando a Pluggy altera o `external_id` da parcela `1/T` (ou `N/T`) na transição de `PENDING` para `POSTED`.

### Visão Dupla nos Dias 9 e 10 no Telegram e Selo de Fatura em `/revisao`
- **E07-FR-05 — Relatório empilhado de visão dupla nos dias 9 e 10 em BRT (agendado e sob demanda):** O sistema pode, nos **dias 9 e 10 em BRT (`UTC-3`)**, tanto nos ciclos agendados (`07h/22h BRT`) quanto no disparo sob demanda (`POST /api/reports/telegram`), calcular os indicadores de burn-rate em centavos assinados (sem `abs()`, somente `confirmada`) para **duas competências** — (a) **Bloco 1 — Fatura Atual (fechando):** competência `MM/YYYY`, total gasto confirmado, saldo restante e visão resumida das categorias relevantes/estouradas; e (b) **Bloco 2 — Próxima Fatura (em andamento desde o dia 9):** competência seguinte `MM/YYYY`, total já comprometido (compras desde o dia 9 + parcelas projetadas/futuras confirmadas), saldo restante, meta diária, contagem de parcelados/última parcela e resumo por categoria — enviando **1 única mensagem resumida empilhada** no Telegram, enquanto mantém integralmente inalterado o relatório de fatura única nos dias `1–8` e `11–31` em BRT, resultando em visibilidade completa da virada sem spam e com zero regressão no restante do mês.
- **E07-FR-06 — Garantia de tamanho seguro da URL GET no CallMeBot / Telegram:** O sistema pode garantir que a mensagem empilhada dos dias 9–10 (incluindo eventual aviso conciso de saúde Pluggy) permaneça com folga abaixo do limite seguro de comprimento da URL GET do CallMeBot/Telegram após `urllib.parse.quote` — adotando formato enxuto e compactação determinística quando necessário (priorizando totais, saldos, meta diária, categorias estouradas/mais relevantes e alerta de saúde) — resultando em 0 falhas HTTP `414 URI Too Long` e 0 truncamentos silenciosos.
- **E07-FR-07 — Selo de competência da fatura (`Fat. YYYY-MM`) nos cards pendentes em `/revisao`:** A interface mobile-first de `/revisao` pode exibir um selo legível **`Fat. YYYY-MM`** em cada card da fila pendente (derivado do campo `invoice_date` já retornado por `GET /api/reviews/pending`, sem embutir dados financeiros no SSR e sem alterar `/transacoes`), resultando em identificação imediata pelo Bruno de quais compras dos dias 9–10 pertencem à fatura que está fechando e quais já foram alocadas na próxima fatura.

### Saúde dos Itens Pluggy e Higiene de Logs
- **E07-FR-08 — Monitoramento proativo da saúde dos itens Pluggy (`GET /items/{itemId}`) com telemetria segura:** Durante a sincronização (`:30` e `07h/22h BRT`), o sistema pode consultar `GET /items/{itemId}` para `santander_aa` e `itau_azul` obtendo `status`, `executionStatus` e `lastUpdatedAt`, classificando cada cartão como saudável ou degradado (status de erro/ação necessária como `LOGIN_ERROR`, `WAITING_USER_INPUT`, `OUTDATED`, `ERROR` ou `lastUpdatedAt` ausente / com mais de **24 horas** em UTC) e registrando a linha estruturada segura `pluggy_item_health` nos logs (sem credenciais nem `itemId`), degradando graciosamente com warning sanitizado caso a consulta de saúde falhe sem derrubar o sync de contas/faturas/transações, resultando em observabilidade contínua dos conectores Open Finance.
- **E07-FR-09 — Aviso conciso de alerta de sincronização no Telegram (07h/22h e sob demanda; nunca no `:30`):** Quando ao menos um cartão monitorado estiver classificado como degradado (`status` de erro/expiração ou > 24h sem atualização), o sistema pode anexar um **aviso conciso de alerta de sincronização** no relatório do Telegram enviado nos ciclos agendados (`07h/22h BRT`) e no disparo sob demanda (`POST /api/reports/telegram`), informando o cartão afetado e o motivo resumido (ex.: erro de login/consentimento ou atraso em horas) sem expor `itemId` ou credenciais, e **nunca** disparando Telegram no job horário silencioso `--sync-only` do minuto `:30`, resultando em alerta tempestivo para renovação Open Finance sem spam horário.
- **E07-FR-10 — Higiene e segurança de logs HTTP (`httpx` / `httpcore` em `WARNING`):** O sistema pode configurar explicitamente os loggers `httpx` e `httpcore` no nível `WARNING` na inicialização da aplicação web (`src/app/main.py`) e do agendador (`src/scripts/run_cron.py`), mantendo a sanitização defensiva em exceções HTTP (`redact_secrets`), resultando em eliminação total do vazamento de `CALLMEBOT_USER`, tokens Pluggy e texto integral do relatório financeiro nos logs de produção.

## Rules, edge cases and failure modes

```mermaid
stateDiagram-v2
    [*] --> PendingSantander: Compra PENDING Santander AA (billId = null)
    PendingSantander --> FaturaMesAtual: Data compra BRT dia <= 8 (respeita >= card_open_month)
    PendingSantander --> FaturaProximoMes: Data compra BRT dia >= 9 (respeita >= card_open_month)

    [*] --> ProjecaoAntecipada: Dia >= 9 BRT ou card_open_month < target_month (parcela N+1/T)
    ProjecaoAntecipada --> ProjecaoAntecipada: Re-sync ou /bills chega (dedup forte evita duplicar)
    ProjecaoAntecipada --> LancamentoOficial: Fatura fecha com billId oficial (promocao in-place preserva revisao)

    FaturaMesAtual --> LancamentoOficial: Fatura fecha em /bills (billId oficial corrige invoice_date se fronteira)
    FaturaProximoMes --> LancamentoOficial: Fatura fecha em /bills (billId oficial corrige invoice_date se fronteira)
```

### Regras de calendário, corte real, projeção e relatório

| Regra | Comportamento esperado |
| --- | --- |
| **Ciclo oficial em BRT (`UTC-3`)** | Permanece inalterado: `day <= 10` → mês corrente (`YYYY-MM`); `day >= 11` → mês seguinte (`add_one_month`). Todas as decisões de calendário usam `BRT = UTC-3`, nunca `UTC.date()`. |
| **Corte real de `PENDING` no Santander AA** | Converte `tx.date` para `BRT`: se `tx_brt.day <= 8`, mês candidato = `tx_brt (YYYY-MM)`; se `tx_brt.day >= 9`, mês candidato = `add_one_month(tx_brt)`. Aplica `max(candidato, card_open_month)` para jamais alocar `PENDING` em fatura já fechada. |
| **Alocação de `PENDING` no Itaú Azul** | Inalterada: usa `billForecastDate` quando `>= card_open_month`, com fallback para `card_open_month`, sem projeção artificial. |
| **Prevalência de `billId` oficial e janela `prev_cycle_month`** | Quando `billId != null`, o mês oficial de `/bills` (`dueDate`) sempre prevalece sobre a estimativa inicial. Faturas com `bill_month >= prev_cycle_month` são elegíveis a reconciliação/promoção in-place e correção de `invoice_date`; faturas com `bill_month < prev_cycle_month` são descartadas como `skipped_historical`. |
| **Projeção antecipada Santander AA** | Ativa quando `reference_date.day >= 9` em BRT (projetando para `next_cycle_month` nos dias 9–10) ou quando `card_open_month < current_cycle_month` (projetando para `current_cycle_month` nos dias 11+ enquanto `/bills` atrasa). Fonte primária: `last_bill_id` quando já cobre o mês anterior ao alvo; fonte de contingência antecipada: parcelas ativas (`1 <= N < T`) do mês anterior ao alvo presentes no PostgreSQL/Pluggy (excluindo `ignorada` se apropriado ou herdando status conforme regra de revisão). |
| **Deduplicação forte de parcelas projetadas** | Antes de inserir qualquer projeção `N+1/T` para `target_month`, verifica se já existe no banco (projetada ou real) uma parcela compatível por `(card_key, installment=N+1, total_installments=T, invoice_month=target_month, normalize_merchant_key, _amounts_compatible)` — impedindo duplicação entre projeção antecipada (base DB) e projeção pós-`/bills` (base `last_bill_id`). |
| **Herança de confirmação da parcela anterior** | Busca primeiro por `external_id == prev_tx_id`; se não encontrar (ex.: UUID mudou entre `PENDING` e `POSTED`), busca por `(card_key, installment=N, total_installments=T, review_status == "confirmada")` filtrando por `normalize_merchant_key` e `_amounts_compatible`, **independentemente** de `external_id` ser nulo ou preenchido. |
| **Janela de visão dupla no Telegram** | Ativada exclusivamente quando `brt_today.day in (9, 10)` tanto em `run_jobs()` (07h/22h BRT) quanto em `build_and_send_burn_rate_report()` (`POST /api/reports/telegram`). Nos dias `1–8` e `11–31`, envia o formato único atual. |
| **Saúde dos itens Pluggy** | Item é considerado degradado quando `status` está em conjunto de erro/ação (`LOGIN_ERROR`, `WAITING_USER_INPUT`, `OUTDATED`, `ERROR`, `USER_INPUT_TIMEOUT`, etc. ou qualquer status diferente de `UPDATED`/`UPDATING`) **ou** quando `lastUpdatedAt` está ausente/inválido ou com idade `> 24 horas` em UTC. |
| **Nível de log HTTP** | `logging.getLogger("httpx").setLevel(logging.WARNING)` e `logging.getLogger("httpcore").setLevel(logging.WARNING)` aplicados na inicialização de `src/app/main.py` e `src/scripts/run_cron.py`. |

### Casos de borda e modos de falha

| Caso / Borda | Comportamento esperado do produto |
| --- | --- |
| **Compra Santander dia 8 às 23h50 BRT (já dia 9 em UTC)** | Conversão obrigatória de `tx.date` para `BRT (UTC-3)` garante classificação como dia 8 → fatura do mês atual, não do mês seguinte. |
| **Compra de fronteira que o banco fechou no mês oposto ao estimado** | Assim que a fatura fecha em `/bills` (`billId != null`), o `invoice_date` é corrigido automaticamente para a competência oficial, mantendo intactos `category_name`, `suggested_category`, `review_status` e `reviewed_at` (`E07-INV-3`). |
| **Fatura `prev_cycle_month` fechando nos dias 11–13 com lançamentos antigos não presentes no banco** | Para `bill_month == prev_cycle_month`, reconcilia e corrige `invoice_date` de transações existentes por `external_id` e promove projeções correspondentes in-place sem reimportar lançamentos históricos de meses encerrados anteriores a `prev_cycle_month` (e evitando inundar a fila com itens fechados que ficariam invisíveis em `/revisao`, ver `E07-OQ-2`). |
| **Parcela `1/T` feita no mês anterior cujo `external_id` mudou de `PENDING` para `POSTED`** | O fallback de `_find_previous_confirmed_installment` (sem filtro `external_id IS NULL`) localiza a parcela `1/T` já confirmada pelo Bruno e herda categoria + status `confirmada` na projeção `2/T`. |
| **Duas parcelas do mesmo estabelecimento com mesmo `N/T` e valores diferentes** | O pareamento por `normalize_merchant_key` + `_amounts_compatible` + desempate por menor diferença absoluta de centavos evita cruzar compras distintas. |
| **Projeção antecipada no dia 9 seguida de fechamento de `/bills` no dia 11** | A deduplicação forte impede criar segunda projeção no dia 11; quando a parcela real do novo ciclo chegar no fechamento seguinte, a promoção in-place substitui o único registro projetado preservando a decisão do Bruno. |
| **Mensagem empilhada nos dias 9–10 + alerta de saúde próximo ao limite de URL CallMeBot** | O formatador impõe um teto explícito de tamanho da URL codificada (ex.: bem abaixo do limite prático GET de ~4 KB–8 KB do CallMeBot/proxies), compactando categorias de menor impacto (mantendo sempre totais, saldos, meta diária, categorias estouradas e aviso de saúde) para nunca falhar com HTTP `414 URI Too Long`. |
| **Erro de rede/timeout em `GET /items/{itemId}`** | Registra warning sanitizado (sem `itemId` nem segredos) e continua sincronizando `/accounts`, `/bills` e `/v2/transactions` normalmente; não bloqueia o envio do relatório no Telegram. |
| **Cartão em `LOGIN_ERROR` ou > 24h desatualizado durante o job `:30` (`--sync-only`)** | Apenas registra `pluggy_item_health ... healthy=false` nos logs (e atualiza o último estado de saúde conhecido); **nunca** dispara Telegram no minuto `:30` (`E07-INV-4`). O aviso aparecerá no próximo ciclo 07h/22h BRT ou no disparo sob demanda. |
| **Estorno negativo (`amount_cents < 0`) na fatura atual ou na próxima nos dias 9–10** | Mantém aritmética assinada sem `abs()` nos dois blocos da mensagem empilhada, abatendo categoria e total da respectiva fatura (`E07-INV-2`). |
| **Falha no envio HTTP ao CallMeBot (timeout / 4xx / 5xx)** | Como `httpx`/`httpcore` estão em `WARNING` e `notify_service.py` mascara `CALLMEBOT_USER` e evita logar a query `text=...`, nenhum segredo nem dado financeiro vaza nos logs mesmo em erro (`E07-INV-1`). |

## Instrumentation

| Medida / Sinal | O que registra | Onde é lido e por quem | Prova qual KR |
| --- | --- | --- | --- |
| **E07-M1 — Telemetria de virada e reconciliação por competência (`pluggy_sync_summary` + `cycle_reconciliation`)** | Contagens de projeções antecipadas, promoções in-place, correções de `invoice_date` por `billId` oficial e totais por cartão/competência (`cycle=YYYY-MM`) — sem valores individuais nem credenciais. | Logs do Railway + conferência contra apps Santander AA e Itaú Azul pelo Bruno (dias 8–13). | `E07-KR-1` |
| **E07-M2 — Telemetria de disparo Telegram (`telegram_report_dispatch`)** | Evento estruturado no envio (07h/22h BRT e sob demanda) registrando `mode=<single|dual>`, `cycles=<YYYY-MM[,YYYY-MM]>`, `url_length=<int>`, `compacted=<true|false>`, `health_alert=<true|false>` e `status=<ok|error>` — sem texto do relatório nem `CALLMEBOT_USER`. | Logs do Railway, conferidos pelo Bruno após os dias 9–10. | `E07-KR-2` |
| **E07-M3 — Telemetria de saúde dos itens Pluggy (`pluggy_item_health`)** | Evento estruturado por cartão a cada varredura contendo `card_key`, `status`, `execution_status`, `stale_hours` e `healthy=<true|false>` — sem `itemId`, tokens ou segredos. | Logs do Railway, conferidos pelo Bruno após 1 semana. | `E07-KR-3` |
| **E07-M4 — Auditoria de higiene de logs HTTP** | Conferência nos logs do Railway (serviço web + CRON) verificando 0 linhas `INFO` de `httpx`/`httpcore`, 0 ocorrências de `CALLMEBOT_USER`, `itemId` ou texto do relatório financeiro. | Logs do Railway, conferidos pelo Bruno após 1 semana em produção. | `E07-KR-4` |

## Seams

```mermaid
sequenceDiagram
    participant Cron as CRON (:30 e 07h/22h BRT)
    participant Sync as sync_service + pluggy_client
    participant Pluggy as API Meu Pluggy
    participant DB as PostgreSQL (Railway)
    participant Intel as intel_service
    participant Notify as report_service + notify_service
    participant TG as Telegram (CallMeBot)
    participant Web as /revisao (web_shell)

    Note over Cron,DB: Varredura (:30 silenciosa ou 07h/22h BRT)
    Cron->>Sync: run_sync_and_reconcile()
    Sync->>Pluggy: GET /items/itemId (Santander AA e Itaú Azul)
    Pluggy-->>Sync: status, executionStatus, lastUpdatedAt
    Sync->>DB: Registra pluggy_item_health (e persiste snapshot de saúde)
    Sync->>Pluggy: GET /accounts, /bills, /v2/transactions
    Pluggy-->>Sync: Faturas fechadas + PENDING
    Sync->>DB: Aplica corte dia 8 BRT (Santander), reconcilia prev_cycle_month e projeta parcelas N+1/T antecipadas (dedup forte)

    Note over Cron,TG: Somente 07h/22h BRT ou POST /api/reports/telegram (nunca :30)
    Cron->>Intel: Calcula burn-rate (1 ciclo nos dias 1-8/11-31; 2 ciclos nos dias 9-10 BRT)
    Intel->>DB: Lê transações confirmada (centavos assinados) por competência + limites
    DB-->>Intel: Totais, categorias e parcelados por competência
    Intel-->>Notify: Estatísticas (única ou dupla) + alertas de saúde Pluggy
    Notify->>TG: GET CallMeBot dentro do teto seguro de URL (httpx/httpcore em WARNING)
    TG-->>Notify: 200 OK (registra telegram_report_dispatch sem dados financeiros)

    Note over Web,DB: Revisão mobile-first em /revisao
    Web->>DB: GET /api/reviews/pending (X-API-Key)
    DB-->>Web: Itens pendentes com invoice_date
    Web-->>Web: Renderiza cards com selo Fat. YYYY-MM
```

| Integração / Fronteira | O que este épico precisa ou oferece | Responsável | Comportamento se indisponível |
| --- | --- | --- | --- |
| **API Meu Pluggy (`GET /items/{itemId}`)** | Nova leitura de metadados de saúde (`status`, `executionStatus`, `lastUpdatedAt`) dos 2 itens monitorados, somada a `/accounts`, `/bills` e `/v2/transactions`. | Pluggy / Open Finance | Falha isolada em `GET /items/{itemId}` gera warning sanitizado e não derruba o sync de faturas/transações. |
| **Motor de sync (`src/app/services/sync_service.py`)** | Incorpora corte do dia 8 BRT no Santander AA (`PENDING`), janela `prev_cycle_month` para `/bills`, projeção antecipada com deduplicação forte e correção de `_find_previous_confirmed_installment`. | Aplicação atual (`rel_gastos_organizze`) | Rollback isolado por cartão preserva o estado persistido no PostgreSQL. |
| **Motor de inteligência (`src/app/services/intel_service.py`)** | Generaliza cálculo de burn-rate para aceitar uma competência alvo (`target_year`, `target_month`) mantendo retrocompatibilidade total da assinatura atual e permitindo compor os 2 blocos nos dias 9–10 BRT. | Aplicação atual (`rel_gastos_organizze`) | Fallback interno de `FALLBACK_LIMITS` permanece ativo se tabela de limites estiver indisponível. |
| **Formatador e envio Telegram (`notify_service.py` / `report_service.py` / `reports.py`)** | Suporta 1 mensagem empilhada nos dias 9–10 BRT, aviso conciso de saúde Pluggy, controle explícito de comprimento da URL GET e log seguro `telegram_report_dispatch`, preservando `_report_lock` (`HTTP 409`) no disparo sob demanda. | Aplicação atual + CallMeBot | Falha no CallMeBot retorna `502` sob demanda / `telegram=error` no cron, sem vazar `CALLMEBOT_USER` nem texto do relatório. |
| **Shell web `/revisao` (`src/app/api/web_shell.py`)** | Adiciona o selo `Fat. YYYY-MM` nos cards pendentes usando `invoice_date` já fornecido por `GET /api/reviews/pending`, sem alteração em `/transacoes`, `/limites` ou SSR. | Aplicação atual (`rel_gastos_organizze`) | Sem nova dependência externa; falha da API mantém tratamento padrão da tela. |
| **Inicialização de logging (`src/app/main.py` e `src/scripts/run_cron.py`)** | Rebaixa loggers `httpx` e `httpcore` para `WARNING` em ambos os pontos de entrada (servidor web e cron). | Aplicação atual (`rel_gastos_organizze`) | Sem dependência externa; ativo desde o boot do processo. |
| **Agendador CRON (`Dockerfile` / `src/scripts/run_cron.py`)** | Mantém os mesmos horários (`:30` silencioso via `--sync-only` e `07h/22h BRT` completo), garantindo que alertas de saúde e visão dupla só disparem Telegram fora do `--sync-only`. | Infraestrutura Railway (Bruno) | Falha pontual no sync continua preservando envio do relatório nos ciclos 07h/22h com último estado confirmado. |

## Changes to the parent

Alterações recomendadas para sincronização no [PRD pai](../prd-v1/prd-v1.md) e na [Iniciativa](../initiative-rel-gastos-organizze.md) (não aplicadas diretamente neste arquivo; a adoção na árvore de tickets fica sob responsabilidade da Sofia / `bmad-agent-po`):

1. **PRD pai (`prd-v1.md` — futura `v1.4`, incorporando também o E06 se ainda pendente):**
   - **Seção 3.2 (Jornadas) e Seção 4.2 (Inteligência de Gastos):** Documentar a visão dupla empilhada em 1 mensagem resumida no Telegram nos dias 9 e 10 em BRT (agendada 07h/22h e sob demanda), mantendo o formato único nos demais dias.
   - **Seção 4.1 (Integração e Captura) e Seção 8 (Regras de Negócio):** Documentar a regra real de corte do dia 8 em BRT para `PENDING` do Santander AA com prevalência do `billId` oficial no fechamento (incluindo reconciliação da fatura imediatamente anterior `prev_cycle_month`), a projeção antecipada resiliente de parcelas recorrentes do Santander AA com deduplicação forte e o monitoramento proativo de saúde dos itens Pluggy (`GET /items/{itemId}`) com alerta conciso no Telegram (nunca no job `:30`).
   - **Seção 5 (`NFR-05` / `NFR-06`):** Reforçar o requisito operacional de rebaixamento de loggers HTTP (`httpx`/`httpcore` em `WARNING`) para impedir vazamento de `CALLMEBOT_USER` e payloads financeiros nos logs.
2. **Iniciativa (`initiative-rel-gastos-organizze.md`):**
   - Adicionar `prd-epic-virada-ciclo-e-resiliencia-pluggy.md` em `sources` e `References`.
   - Adicionar requisito `R19 (E07 / prd-epic-virada-ciclo-e-resiliencia-pluggy)` preservando `R1..R18` sem renumeração.
   - Atualizar `Notes` registrando a promoção de `E06-OQ-1` e o encerramento de `E05-OQ-2` como escopo adotado no Épico 7 (`E07`).

## Chunky story slice map

Fatiamento proposto em **3 stories verticais coesas de ponta a ponta** (cada fatia entrega valor operacional verificável com regras de negócio, telemetria e testes automatizados):

1. **E07-S1 — Corte real do dia 8, reconciliação da fatura recém-fechada e projeção resiliente do Santander AA**
   - *Resultado:* Atualiza `sync_service.py` para alocar `PENDING` do Santander AA pela data de compra em BRT (`<= 8` mês atual, `>= 9` mês seguinte, piso `>= card_open_month`) mantendo Itaú Azul intocado; corrige o descarte prematuro de `prev_cycle_month` (`skipped_historical`) garantindo prevalência do `billId` oficial com correção de `invoice_date` e promoção in-place sem violar `E07-INV-3`; implementa projeção antecipada resiliente de parcelas `N+1/T` a partir do dia 9 ou quando `card_open_month < target_month` com deduplicação forte; corrige `_find_previous_confirmed_installment` removendo a restrição `external_id IS NULL`; e adiciona testes cobrindo fronteira dia 8/9 BRT, virada de ano, atraso de `/bills` e idempotência.
   - *Jornadas cobertas:* `E07-UJ-1` (passo 1) e `E07-UJ-2` (passos 1–4) + fluxos alternativos de fronteira BRT, virada de ano e mudança de `external_id`.
2. **E07-S2 — Visão dupla empilhada no Telegram nos dias 9 e 10 e selo de fatura em `/revisao`**
   - *Resultado:* Estende `intel_service.py`, `notify_service.py` e `report_service.py` (além de `run_cron.py`) para calcular e enviar **1 única mensagem resumida empilhada** (Bloco 1 Fatura Atual fechando + Bloco 2 Próxima Fatura em andamento) exclusivamente nos dias **9 e 10 em BRT** tanto às 07h/22h BRT quanto em `POST /api/reports/telegram`, mantendo o formato único intacto nos dias 1–8 e 11–31, garantindo teto seguro de comprimento da URL GET do CallMeBot com compactação determinística e log `telegram_report_dispatch`, e adicionando o selo **`Fat. YYYY-MM`** nos cards pendentes em `/revisao` (`web_shell.py`).
   - *Jornadas cobertas:* `E07-UJ-1` (passos 2–4) + fluxos alternativos de 17 categorias ativas no limite de URL, próxima fatura zerada e estornos negativos nos dois blocos.
3. **E07-S3 — Monitoramento proativo de saúde Pluggy (`GET /items/{itemId}`), alerta no Telegram e higiene de logs HTTP**
   - *Resultado:* Adiciona leitura resiliente de `GET /items/{itemId}` em `pluggy_client.py` / `sync_service.py` com emissão da telemetria segura `pluggy_item_health` (sem `itemId`/credenciais) e detecção de erro/expiração ou atraso > 24h; integra o aviso conciso de alerta de sincronização no relatório Telegram (07h/22h BRT e `POST /api/reports/telegram`, respeitando o teto de URL e preservando silêncio estrito no job `:30` `--sync-only`); e rebaixa os loggers `httpx` e `httpcore` para `WARNING` em `main.py` e `run_cron.py` com testes automatizados anti-vazamento.
   - *Jornadas cobertas:* `E07-UJ-3` (passos 1–4) + fluxos alternativos de falha em `GET /items/{itemId}`, silêncio no `--sync-only` e erro HTTP no CallMeBot sem vazamento.

### Matriz de 100% de cobertura (FRs e Instrumentação)

| Requisito / Medida | Handle | Story dona |
| --- | --- | --- |
| `E07-FR-01` | Alocação de `PENDING` do Santander AA pelo corte real do dia 8 em BRT | `E07-S1` |
| `E07-FR-02` | Verdade oficial de `/bills` no fechamento e janela de reconciliação de `prev_cycle_month` | `E07-S1` |
| `E07-FR-03` | Projeção antecipada e resiliente de parcelas recorrentes do Santander AA com deduplicação forte | `E07-S1` |
| `E07-FR-04` | Herança resiliente de categoria e confirmação na parcela anterior do Santander AA | `E07-S1` |
| `E07-FR-05` | Relatório empilhado de visão dupla nos dias 9 e 10 em BRT (agendado e sob demanda) | `E07-S2` |
| `E07-FR-06` | Garantia de tamanho seguro da URL GET no CallMeBot / Telegram | `E07-S2` |
| `E07-FR-07` | Selo de competência da fatura (`Fat. YYYY-MM`) nos cards pendentes em `/revisao` | `E07-S2` |
| `E07-FR-08` | Monitoramento proativo da saúde dos itens Pluggy (`GET /items/{itemId}`) com telemetria segura | `E07-S3` |
| `E07-FR-09` | Aviso conciso de alerta de sincronização no Telegram (07h/22h e sob demanda; nunca no `:30`) | `E07-S3` |
| `E07-FR-10` | Higiene e segurança de logs HTTP (`httpx` / `httpcore` em `WARNING`) | `E07-S3` |
| `E07-M1` | Telemetria de virada e reconciliação por competência (`pluggy_sync_summary` + `cycle_reconciliation`) | `E07-S1` |
| `E07-M2` | Telemetria de disparo Telegram (`telegram_report_dispatch`) | `E07-S2` |
| `E07-M3` | Telemetria de saúde dos itens Pluggy (`pluggy_item_health`) | `E07-S3` |
| `E07-M4` | Auditoria de higiene de logs HTTP | `E07-S3` |

## Open questions

- **E07-OQ-1 — Mecanismo de leitura da saúde Pluggy no disparo sob demanda (`POST /api/reports/telegram`)** *(Dono: Winston na arquitetura do `E07` · Quando: design técnico antes da `E07-S3` · Bloqueia: apenas detalhe de implementação da `E07-S3`)* — Definir se `POST /api/reports/telegram` lê um snapshot leve de saúde persistido no PostgreSQL durante as varreduras (`:30` e `07h/22h`, evitando latência/dependência extra da Pluggy no clique do botão) ou se executa consulta rápida `GET /items/{itemId}` com timeout curto e degradação graciosa.
- **E07-OQ-2 — Regra de anti-backfill para itens inéditos em `prev_cycle_month` nos dias 11–13** *(Dono: Winston na arquitetura do `E07` · Quando: design técnico antes da `E07-S1` · Bloqueia: apenas detalhe de borda da `E07-S1`)* — Quando a fatura recém-fechada (`prev_cycle_month`) chega em `/bills` nos dias 11–13, definir precisamente como tratar transações dessa fatura que já existem (`external_id` → corrige `invoice_date`) e projeções (`_find_matching_projection` → promove in-place) vs. eventuais lançamentos inéditos de `prev_cycle_month` (garantindo que nunca haja importação retroativa indesejada nem criação de pendências invisíveis ao filtro `invoice_date >= current_cycle_month` de `/revisao`).
- **E07-OQ-3 — Encerramento de `E05-OQ-2` e `E06-OQ-1` e continuidade de `E05-OQ-1`** *(Informativo · Dono: Bruno)* — Este épico absorve e encerra formalmente **`E06-OQ-1`** (visão dupla nos dias 9 e 10) e **`E05-OQ-2`** (alerta proativo de expiração/falha Open Finance no Telegram). Permanece estacionado para épico futuro apenas **`E05-OQ-1`** (reativação da captura instantânea Apple Wallet / iOS Shortcuts com conciliação Pluggy).
