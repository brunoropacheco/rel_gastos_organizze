---
title: "Epic PRD — Consulta e Edição Retroativa de Transações"
template: prd-epic
version: 1.0.0
status: final
created: "2026-12-07"
updated: "2026-12-07"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
  - src/app/api/reviews.py
  - src/app/api/web_shell.py
  - src/app/main.py
  - src/app/models/transaction.py
  - src/app/schemas/review.py
  - src/app/services/intel_service.py
  - src/app/services/pluggy_categories.py
---

# Epic PRD — Consulta e Edição Retroativa de Transações

## Table of Contents

- [Context](#context) — objetivo, escopo, metas por banda e invariantes do épico E06
- [Journeys and flows](#journeys-and-flows) — consulta filtrada de histórico e edição retroativa mobile-first
- [Requirements](#requirements) — requisitos funcionais testáveis (`E06-FR-01` a `E06-FR-08`)
- [Rules, edge cases and failure modes](#rules-edge-cases-and-failure-modes) — transições retroativas, regras de filtro, bordas e falhas
- [Instrumentation](#instrumentation) — telemetria segura e verificação das metas pós-go-live
- [Seams](#seams) — fronteiras com `/revisao`, `/limites`, `sync_service`, `intel_service` e relatório Telegram
- [Changes to the parent](#changes-to-the-parent) — impactos recomendados no PRD pai e na iniciativa
- [Chunky story slice map](#chunky-story-slice-map) — fatiamento vertical por jornada e matriz 100% de cobertura
- [Open questions](#open-questions) — próximo épico priorizado (`E07` — visão dupla nos dias 9 e 10) e itens estacionados

## Context

- **Documento pai:** [PRD — Co-Piloto Financeiro Organizze](../prd-v1/prd-v1.md) (`v1.2`, requisitos herdados de burn-rate `FR-05`/`FR-07`, persistência em PostgreSQL `FR-08`/`FR-09` e segurança `NFR-01` a `NFR-07`) e [Iniciativa rel_gastos_organizze](../initiative-rel-gastos-organizze.md).
- **Base operacional anterior (`E05`):** [Epic PRD — Migração Organizze para Meu Pluggy](../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md) (`v1.2.0`), que entregou a fila mobile-first `/revisao`, a proteção contra mutação conflitante em `POST /api/reviews/batch`, a imutabilidade pós-revisão frente ao sync do Meu Pluggy e o disparo sob demanda `POST /api/reports/telegram`.
- **Problema atual:** No corte do Épico 5, depois que Bruno confirma ou ignora uma transação em `/revisao`, ela desaparece da interface web — não existe forma no produto de consultar lançamentos já revisados por fatura, cartão, categoria ou estabelecimento, nem de corrigir uma categoria escolhida por engano ou restaurar uma transação ignorada indevidamente sem acessar o PostgreSQL manualmente.
- **Objetivo do épico (`E06`):** Criar uma nova tela mobile-first de histórico e manutenção de lançamentos revisados em **`/transacoes`**, acessível como **3ª aba no topo** ao lado de `Revisão` (`/revisao`) e `Limites` (`/limites`), oferecendo **filtros combináveis** (nome/descrição, categoria, fatura `YYYY-MM` e cartão, com visibilidade clara de transações `confirmada` e `ignorada`) e **edição retroativa** controlada (alteração entre as 17 categorias fixas e alternância de status `confirmada ↔ ignorada`), preservando todas as invariantes de segurança, centavos assinados, imutabilidade de `suggested_category` e proteção contra sobrescrita nas varreduras futuras do Meu Pluggy.
- **Fora de escopo neste épico:**
  - **Visão dupla de fatura nos dias 9 e 10 (estacionado como próximo épico priorizado `E07`):** embora o ciclo vire no dia 11, na prática apenas compras até o fim do dia 8 entram na fatura do mês corrente; a partir do dia 9, Bruno precisará visualizar a fatura do mês seguinte junto com a fatura do mês atual durante os dias 9 e 10 (registrado em `E06-OQ-1`).
  - Totalizador dinâmico agregado (soma de valores filtrados) na tela `/transacoes` — não solicitado neste corte; não inflar o escopo além de busca, listagem e edição retroativa.
  - Exportação CSV/Excel, relatórios customizados ou gráficos na tela de transações.
  - Edição de descrição, valor (`amount_cents`), data da compra (`date`), data da fatura (`invoice_date`), cartão ou número de parcelas; exclusão física de registros.
  - Carga ou importação retroativa de faturas antigas que não existem no PostgreSQL.
  - Inclusão de transações `pendente` (permanecem exclusivas de `/revisao`), registros `source="webhook"` (permanecem isolados), conta corrente, débito, PIX ou multiusuário.
- **Metas de sucesso (medidas 2 semanas após ir ao ar):**

| Key Result | Passável | Bom | Excelente | Como medir em produção |
| --- | --- | --- | --- | --- |
| **E06-KR-1 — Agilidade de localização e correção no celular** | ≤ 60 s por correção | ≤ 20 s por correção | ≤ 10 s por correção | Tempo percebido pelo Bruno no celular para filtrar uma transação revisada e concluir troca de categoria ou alternância `confirmada ↔ ignorada`, apoiado pelos eventos `E06-M1`. |
| **E06-KR-2 — Integridade pós-edição frente aos re-syncs do Pluggy** | 100% preservadas sem sobrescrita (0 regressões) | 100% preservadas + `suggested_category` intacto | 100% preservadas + reflexo exato no burn-rate / Telegram | Conferir via `E06-M2` que 0 transações editadas retroativamente tiveram categoria/status revertidos por varreduras horárias ou 07h/22h BRT e que `suggested_category` permaneceu inalterado. |
| **E06-KR-3 — Independência de SQL manual para correções** | ≥ 80% das correções feitas pela web | ≥ 95% das correções feitas pela web | 100% das correções feitas em `/transacoes` | Comparar contagem de eventos `transaction_retroactive_edit` (`E06-M1`) com eventuais intervenções manuais no banco do Railway nas 2 primeiras semanas. |

- **Invariantes que regem este épico:**
  - **E06-INV-1 — Sigilo de credenciais e SSR sem dados financeiros:** Nenhuma credencial aparece em código, logs ou respostas HTTP (herdado de [NFR-05](../prd-v1/prd-v1.md#5-requisitos-não-funcionais-nfrs) e `E05-INV-1`); nenhum dado de transação ou fatura é embutido no HTML SSR de `/transacoes`, exigindo autenticação por `X-API-Key` em todas as leituras e mutações da API.
  - **E06-INV-2 — Aritmética em centavos inteiros assinados:** Todo valor monetário continua armazenado e somado em centavos inteiros (`amount_cents`), sem floats e sem `abs()`; estornos permanecem negativos (`< 0`) abatendo a categoria e o total da fatura sempre que estiverem `confirmada`.
  - **E06-INV-3 — Imutabilidade de `suggested_category`:** Nenhuma edição retroativa de categoria ou status pode alterar o campo `suggested_category` original da transação, preservando intacta a auditoria de acurácia do de-para (`E05-KR-3` / `E05-M2`).
  - **E06-INV-4 — Imutabilidade frente ao sync automático do Pluggy:** Varreduras futuras do Meu Pluggy (horárias `:30` e ciclos 07h/22h BRT) nunca sobrescrevem `category_name` nem `review_status` de transações `confirmada` ou `ignorada`. Apenas a ação manual explícita do Bruno no endpoint dedicado de edição retroativa pode alterar esses campos, atualizando `reviewed_at` em UTC.
  - **E06-INV-5 — Isolamento de escopo e preservação da fila `/revisao`:** Apenas transações de origem Pluggy (`PLUGGY_SOURCES`: `pluggy` e `pluggy_projected`) dos cartões `santander_aa` e `itau_azul` entram em `/transacoes` e apenas quando já revisadas (`confirmada` ou `ignorada`). Registros `source="webhook"` continuam isolados; categorias permanecem restritas às 17 chaves fixas de `FALLBACK_LIMITS`; `POST /api/reviews/batch` mantém estritamente sua proteção de fila contra mutações conflitantes (`HTTP 409 Conflict`).

## Journeys and flows

```mermaid
flowchart TD
    A["Bruno acessa 3ª aba Transações (/transacoes) no celular"] --> B["Shell carrega HTML sem dados SSR e lê X-API-Key do localStorage"]
    B --> C{"Chave válida?"}
    C -- Não --> D["Exibe solicitação de chave X-API-Key (401/403)"]
    C -- Sim --> E["GET /api/transactions (fatura padrão = ciclo atual BRT ou mais recente)"]
    E --> F["Renderiza filtros combináveis e lista de transações revisadas (confirmada e ignorada)"]
    F --> G{"Ação do Bruno"}
    G -- Filtrar --> H["Combina Nome/Descrição + Categoria + Fatura + Cartão + Status revisado"]
    H --> E
    G -- "Trocar categoria (17 fixas)" --> I["PATCH /api/transactions/{id} (X-API-Key)"]
    G -- "Alternar status (confirmada <-> ignorada)" --> I
    I --> J{"Transação Pluggy já revisada e payload válido?"}
    J -- Não --> K["Retorna erro claro (404 / 409 / 422) sem alterar banco"]
    J -- Sim --> L["Atualiza category_name e/ou review_status + reviewed_at UTC (preserva suggested_category)"]
    L --> M["Atualiza card na tela + log seguro transaction_retroactive_edit"]
    L --> N["Reflete imediatamente no próximo burn-rate (07h/22h BRT ou POST /api/reports/telegram)"]
    L --> O["Re-syncs futuros do Meu Pluggy continuam preservando a decisão manual"]
```

### E06-UJ-1 — Consulta Filtrada de Transações Passadas/Revisadas
- **Protagonista e contexto:** Bruno, no celular, querendo conferir o que já foi lançado e classificado na fatura atual ou em uma fatura anterior (por exemplo, revisar todos os gastos de `delivery` no Santander AA, localizar uma cobrança específica pelo nome do estabelecimento ou encontrar uma transação que ignorou por engano).
- **Ponto de partida:** Bruno toca na aba **Transações** (`/transacoes`) na barra superior de 3 abas (`Revisão` | `Transações` | `Limites`).
- **Passos:**
  1. O shell mobile-first renderiza a página `/transacoes` sem dados embutidos no HTML e reutiliza a chave `X-API-Key` já salva no navegador (ou solicita a chave se ausente/inválida, no mesmo padrão de `/revisao` e `/limites`) (`E06-FR-01`, `E06-FR-08`).
  2. A tela consulta a API autenticada carregando as faturas existentes no PostgreSQL e pré-selecionando de forma inteligente a fatura do **ciclo atual em BRT** (ou a fatura mais recente com itens revisados, caso o ciclo atual ainda não tenha revisadas), exibindo todas as transações revisadas (`confirmada` e `ignorada`) daquele recorte ordenadas da mais recente para a mais antiga (`E06-FR-02`, `E06-FR-03`, `E06-FR-04`).
  3. Bruno combina livremente qualquer subconjunto dos filtros: busca textual por **nome/descrição** (case-insensitive), **categoria** (17 fixas), **fatura** (`YYYY-MM` existente no banco ou `Todas`), **cartão** (`Santander AA` / `Itaú Azul`) e recorte de **status revisado** (`Todas revisadas`, `Confirmadas` ou `Ignoradas`) (`E06-FR-03`, `E06-FR-04`).
  4. **Momento de valor:** Em poucos segundos, Bruno vê exatamente os lançamentos buscados — com data, fatura, cartão, descrição, parcela (quando houver), valor em BRL destacando estornos negativos, categoria atual e status (`confirmada` ou `ignorada`) — sem precisar abrir os apps dos bancos ou consultar o banco de dados diretamente (`E06-FR-02`, `E06-FR-03`).
- **Resolução:** Bruno encontra rapidamente qualquer transação revisada, inclusive itens ignorados anteriormente, mantendo `/revisao` limpa e focada apenas na fila de pendências.

### E06-UJ-2 — Edição Retroativa de Categoria e Status (`confirmada ↔ ignorada`)
- **Protagonista e contexto:** Bruno percebe, ao consultar `/transacoes` ou após ler o relatório do Telegram, que classificou uma compra na categoria errada (ex.: um mercado ficou em `compras` em vez de `alimentacao_casa`), que ignorou por engano uma despesa real (ou estorno) que deveria compor a fatura, ou que confirmou um lançamento que prefere excluir do orçamento.
- **Ponto de partida:** Com a transação já localizada em `/transacoes` (`E06-UJ-1`), Bruno interage diretamente com os controles do card.
- **Passos:**
  1. Para **mudar a categoria**, Bruno seleciona qualquer uma das 17 categorias fixas no seletor do item e confirma o salvamento (`E06-FR-05`).
  2. Para **alternar o status**, Bruno aciona o controle explícito do item:
     - Em uma transação `confirmada`, clica em **Ignorar** para movê-la para `ignorada` (retirando-a do burn-rate);
     - Em uma transação `ignorada`, clica em **Restaurar** (ou **Confirmar**) para movê-la para `confirmada`, garantindo uma categoria válida dentre as 17 chaves fixas (`E06-FR-06`).
  3. O cliente envia a atualização ao endpoint dedicado autenticado por `X-API-Key` bloqueando cliques repetidos no card durante o salvamento. O backend valida a origem Pluggy e o estado revisado, persiste `category_name` e/ou `review_status` com novo `reviewed_at` em UTC, preserva `suggested_category` intacto e registra o evento seguro `transaction_retroactive_edit` (`E06-FR-05`, `E06-FR-06`, `E06-FR-08`, `E06-M1`).
  4. **Momento de valor:** O card exibe feedback claro de sucesso e reflete o novo estado imediatamente na tela (ou ajusta a visibilidade caso um filtro específico de categoria/status esteja ativo). Se a transação pertencer ao ciclo atual, o ajuste já entra automaticamente no próximo cálculo de burn-rate — seja nos envios de 07h/22h BRT ou ao clicar em **"Gerar relatório no Telegram"** em `/revisao` — e permanece protegido contra sobrescrita nas varreduras horárias e diárias do Meu Pluggy (`E06-FR-07`).
- **Resolução:** Erro de classificação ou descarte corrigido em segundos no celular, sem SQL manual, sem corromper métricas do de-para e com reflexo imediato no orçamento.

### Fluxos alternativos relevantes
- **Restauração de transação ignorada anteriormente:** Com o filtro de status em `Todas revisadas` (padrão) ou `Ignoradas`, itens `ignorada` aparecem claramente identificados (badge visual distinto) com ação explícita para restaurar para `confirmada`; se o item estava ignorado sem `category_name` preenchido ou fora das 17 chaves, a interface pré-seleciona sua `suggested_category` válida (ou `outros`) para confirmação em 1 toque (`E06-FR-04`, `E06-FR-06`).
- **Alteração em estorno negativo (`amount_cents < 0`):** Se Bruno reclassificar um estorno de `compras` para `viagem`, o crédito negativo deixa de abater `compras` e passa a abater `viagem` no próximo cálculo de burn-rate; se alternar o estorno de `confirmada` para `ignorada`, ele deixa de abater a categoria e o total (`E06-FR-05`, `E06-FR-06`, `E06-FR-07`).
- **Virada de ciclo sem transações revisadas na fatura atual:** Logo após o dia 10, se o ciclo atual ainda tiver apenas lançamentos `pendente` (nenhuma revisada), a abertura de `/transacoes` seleciona automaticamente a fatura mais recente que contenha transações revisadas (ou `Todas as faturas` se o banco não tiver nenhuma revisada), evitando tela vazia enganosa (`E06-FR-03`).
- **Tentativa de editar item ainda `pendente` ou `webhook` via API retroativa:** O endpoint dedicado rejeita mutação em transação ainda `pendente` com `HTTP 409 Conflict` (orientando uso da fila `/revisao`) e trata IDs inexistentes ou registros `source="webhook"` como `HTTP 404 Not Found` (`E06-FR-02`, `E06-FR-06`, `E06-FR-08`).
- **Duplo clique ou reenvio idêntico:** Durante o salvamento, os controles do item ficam desabilitados na UI; se o backend receber payload idêntico ao estado já persistido (`category_name` e `review_status` iguais), responde sucesso de forma idempotente sem sobrescrever `reviewed_at` (`E06-FR-05`, `E06-FR-06`).

## Requirements

### Navegação e Escopo da Tela de Histórico
- **E06-FR-01 — Terceira aba `/transacoes` no shell mobile-first compartilhado:** O sistema pode expor a rota `GET /transacoes` integrada à barra superior compartilhada com `Revisão` (`/revisao`) e `Limites` (`/limites`) — totalizando 3 abas com alvos de toque confortáveis para celular — preservando `/revisao` dedicada exclusivamente à fila de transações `pendente` e mantendo o shell HTML de `/transacoes` sem nenhum dado de transação embutido no SSR, resultando em navegação direta entre pendências, histórico e limites no celular.
- **E06-FR-02 — Listagem exclusiva de transações Pluggy revisadas:** O sistema pode listar em `/transacoes` e em seu endpoint dedicado de consulta apenas transações de origem Pluggy (`source in ("pluggy", "pluggy_projected")`) dos cartões `santander_aa` e `itau_azul` cujo `review_status` seja `confirmada` ou `ignorada` (excluindo `pendente` e mantendo registros `source="webhook"` totalmente isolados), ordenadas por `date DESC, id DESC` e exibindo data, fatura (`YYYY-MM`), cartão, descrição, indicador de parcela (`N/T` e indicação se projetada), valor assinado em BRL (destacando estornos negativos), categoria atual e status atual, resultando em histórico fiel, limpo e separado da fila de revisão.

### Filtros Combináveis e Visibilidade de Status Revisados
- **E06-FR-03 — Filtros combináveis obrigatórios (nome, categoria, fatura e cartão):** O sistema pode permitir combinar simultaneamente (lógica `AND`) os quatro filtros obrigatórios na consulta de transações revisadas: (a) **nome/descrição** por busca textual case-insensitive de substring em `description`; (b) **categoria** dentre as 17 chaves exatas de `FALLBACK_LIMITS` (ou `Todas`); (c) **fatura** no formato `YYYY-MM` derivada de `invoice_date`, populada dinamicamente com as faturas distintas existentes no PostgreSQL para transações Pluggy revisadas (mais a opção `Todas`) e com seleção padrão inteligente na abertura para o ciclo atual em BRT (ou fatura mais recente com revisadas caso o ciclo atual ainda esteja vazio); e (d) **cartão** (`santander_aa` / `Santander AA`, `itau_azul` / `Itaú Azul` ou `Todos`), além de ação rápida de limpar filtros e paginação/limite controlado para manter fluidez no celular, resultando em busca precisa sobre qualquer fatura presente no banco.
- **E06-FR-04 — Acessibilidade e filtro explícito para transações `confirmada` e `ignorada`:** O sistema pode exibir por padrão ambos os status revisados (`Todas revisadas`: `confirmada` e `ignorada`) com diferenciação visual inequívoca para itens `ignorada`, além de oferecer filtro opcional de status revisado (`Todas revisadas`, `Confirmadas` ou `Ignoradas`) sem expor itens `pendente`, resultando em localização imediata de transações ignoradas para eventual restauração e conferência limpa de itens confirmados.

### Edição Retroativa
- **E06-FR-05 — Alteração retroativa de categoria entre as 17 chaves fixas:** O Bruno pode alterar a `category_name` de qualquer transação Pluggy já revisada em `/transacoes` para qualquer uma das 17 categorias fixas de `FALLBACK_LIMITS` por meio de um endpoint dedicado autenticado por `X-API-Key` (preservando `POST /api/reviews/batch` intacto), atualizando `category_name` e `reviewed_at` em UTC, mantendo `suggested_category` estritamente imutável e impedindo alteração de descrição, valor, data, fatura, cartão, parcelas ou exclusão física, resultando em reclassificação segura sem perda de histórico ou auditoria.
- **E06-FR-06 — Alternância retroativa de status (`confirmada ↔ ignorada`):** O Bruno pode alternar o `review_status` de qualquer transação Pluggy já revisada entre `confirmada` e `ignorada` via o mesmo endpoint dedicado autenticado: ao mudar `confirmada → ignorada`, o lançamento sai do orçamento preservando `suggested_category` e atualizando `reviewed_at` em UTC; ao mudar `ignorada → confirmada`, o sistema exige uma `category_name` válida dentre as 17 chaves fixas (permitindo confirmá-la com a categoria atual/sugerida ou trocá-la no mesmo ato) e atualiza `reviewed_at` em UTC; transições para `pendente` ou edições sobre itens `pendente` são rejeitadas, e reenvios idênticos são idempotentes sem sobrescrever `reviewed_at`, resultando em reversibilidade total de decisões de revisão com segurança.

### Integração com Burn-Rate, Imutabilidade no Sync e Segurança
- **E06-FR-07 — Reflexo imediato no burn-rate/Telegram e proteção frente a re-syncs do Meu Pluggy:** O sistema pode garantir que toda edição retroativa de categoria ou status em transações do ciclo atual reflita imediatamente no próximo cálculo de `intel_service` (ciclos agendados 07h/22h BRT e disparo sob demanda `POST /api/reports/telegram`), preservando aritmética em centavos assinados sem `abs()` (inclusive estornos negativos) e assegurando que varreduras subsequentes do Meu Pluggy (horárias `:30` e ciclos 07h/22h, incluindo promoção in-place de parcelas projetadas do Santander) nunca sobrescrevam a categoria ou o status definidos manualmente pelo Bruno, resultando em consistência total entre `/transacoes`, PostgreSQL e Telegram.
- **E06-FR-08 — Autenticação `X-API-Key`, validação estrita e erros seguros:** O sistema pode proteger todos os endpoints de leitura e edição retroativa de transações com `verify_webhook_api_key` (`X-API-Key`), reutilizar o fluxo de autenticação via `localStorage` já adotado em `/revisao` e `/limites`, rejeitar filtros ou payloads inválidos com `422 Unprocessable Entity`, IDs inexistentes ou registros `webhook` com `404 Not Found`, mutações sobre registros `pendente` com `409 Conflict` e falhas de banco com rollback atômico e `500 Internal Server Error`, sem nunca registrar ou devolver credenciais ou valores financeiros individuais em logs, resultando em operação segura alinhada a `NFR-03` e `NFR-05`.

## Rules, edge cases and failure modes

```mermaid
stateDiagram-v2
    [*] --> pendente: Nova transação Pluggy (gerenciada em /revisao)
    pendente --> confirmada: POST /api/reviews/batch (confirm)
    pendente --> ignorada: POST /api/reviews/batch (ignore)

    confirmada --> confirmada: Edição retroativa em /transacoes (troca categoria; atualiza reviewed_at; suggested_category imutável)
    confirmada --> ignorada: Edição retroativa em /transacoes (Ignorar; sai do burn-rate; atualiza reviewed_at)
    ignorada --> confirmada: Edição retroativa em /transacoes (Restaurar com categoria válida das 17; entra no burn-rate; atualiza reviewed_at)
    ignorada --> ignorada: Edição retroativa em /transacoes (troca categoria; atualiza reviewed_at)

    confirmada --> confirmada: Re-sync Pluggy horário/diário (decisão preservada)
    ignorada --> ignorada: Re-sync Pluggy horário/diário (decisão preservada)
```

### Regras de filtragem e consulta

| Regra | Comportamento esperado |
| --- | --- |
| **Combinação de filtros** | Todos os filtros informados são aplicados em conjunção (`AND`). Parâmetros vazios ou omitidos não restringem a dimensão correspondente. |
| **Busca por nome/descrição** | Substring case-insensitive sobre `Transaction.description` (ex.: `"uber"` encontra `"UBER *TRIP"`), aplicando `strip()` nas bordas; string vazia ou só espaços equivale a sem filtro. |
| **Filtro de categoria** | Aceita apenas uma das 17 chaves exatas de `FALLBACK_LIMITS` (ou omitido/`"all"` para todas); valor desconhecido retorna `422`. |
| **Filtro de fatura (`YYYY-MM`)** | Filtra por ano e mês de `Transaction.invoice_date`; valor malformado fora de `YYYY-MM` (ou mês fora de `01..12`) retorna `422`. A lista de faturas disponíveis retorna apenas meses `YYYY-MM` distintos existentes no PostgreSQL para transações Pluggy revisadas (`invoice_date IS NOT NULL`), ordenados do mais recente ao mais antigo. |
| **Padrão inteligente de fatura na abertura** | Ao abrir `/transacoes` sem filtro explícito, a tela pré-seleciona o ciclo atual em BRT (`get_current_cycle_month()`), se presente na lista de faturas disponíveis; caso contrário, seleciona a fatura mais recente disponível (ou `Todas` se não houver nenhuma transação revisada). |
| **Filtro de cartão** | Aceita `santander_aa`, `itau_azul` ou omitido para ambos; valor desconhecido retorna `422`. |
| **Filtro de status revisado** | Aceita `all` (padrão: `confirmada` + `ignorada`), `confirmada` ou `ignorada`. Rejeita `pendente` com `422` (itens pendentes pertencem exclusivamente a `/revisao`). |
| **Paginação / volume** | Ordenação determinística `date DESC, id DESC` com limite controlado por página (ex.: 50 ou 100 itens por carregamento + controle "Carregar mais" quando houver mais registros), evitando payload excessivo no celular quando `Todas as faturas` estiver selecionado. |

### Casos de borda e modos de falha

| Caso / Borda | Comportamento esperado do produto |
| --- | --- |
| **Transação `ignorada` sem `category_name` preenchido** | Se uma transação ignorada anteriormente em `/revisao` tiver `category_name` nulo ou fora das 17 chaves, a API serializa `category_name` com fallback para `suggested_category` válido (ou `"outros"`), e ao restaurar para `confirmada` o payload exige explicitamente uma categoria válida dentre as 17 chaves fixas. |
| **Restauração ou reclassificação de estorno (`amount_cents < 0`)** | Mantém o sinal negativo intacto em centavos. Quando `confirmada`, abate a categoria escolhida e o total da fatura (podendo deixar o líquido da categoria negativo); quando `ignorada`, deixa de abater. |
| **Edição de parcela projetada (`is_projected = True`) do Santander AA** | Permitida normalmente enquanto já estiver `confirmada` ou `ignorada`. Quando a fatura fechar e o lançamento real chegar pelo Meu Pluggy, a reconciliação in-place preserva a `category_name` e o `review_status` revisados mais recentes sem duplicar a parcela. |
| **Edição de fatura já fechada (ciclo passado)** | Permitida normalmente para manter o histórico correto no PostgreSQL. Não altera o burn-rate do ciclo atual (pois `intel_service` filtra pelo mês do ciclo atual em BRT), mas permanece salva e imutável frente a re-syncs. |
| **Edição de transação que deixa de casar com o filtro ativo** | Ex.: filtro ativo em `Confirmadas` e Bruno clica em **Ignorar** (ou filtro em `delivery` e Bruno muda para `alimentacao_casa`). A operação salva com sucesso, exibe banner de confirmação claro e atualiza a listagem coerente com os filtros ativos (ou remove o card da visão filtrada informando o novo estado). |
| **Duplo clique ou reenvio idêntico na edição retroativa** | Controles do card ficam desabilitados enquanto a requisição está em curso. Reenvio com os mesmos `category_name` e `review_status` já gravados retorna sucesso idempotente sem alterar `reviewed_at` nem emitir erro. |
| **Tentativa de editar item `pendente` via endpoint retroativo** | Rejeitada com `HTTP 409 Conflict` e mensagem clara indicando que o item ainda está pendente e deve ser revisado em `/revisao`. |
| **Tentativa de acessar/editar registro `source="webhook"` ou ID inexistente** | Rejeitada com `HTTP 404 Not Found`, mantendo isolamento completo de registros de webhook. |
| **Chamada simultânea ou antiga em `POST /api/reviews/batch`** | `POST /api/reviews/batch` permanece inalterado: continua rejeitando com `409 Conflict` qualquer tentativa conflitante sobre transação já `confirmada` ou `ignorada`. |
| **Chave `X-API-Key` ausente ou inválida** | Endpoints da API respondem `401`/`403`; a tela `/transacoes` exibe o painel de autenticação padrão solicitando a chave sem renderizar dados parciais e sem vazar a chave em logs. |
| **Erro de banco de dados na persistência retroativa** | Sessão executa `rollback()`, responde `HTTP 500 Internal Server Error` com mensagem amigável, preserva o estado anterior do card na tela e registra log de erro sem segredos nem valores financeiros individuais. |

## Instrumentation

| Medida / Sinal | O que registra | Onde é lido e por quem | Prova qual KR |
| --- | --- | --- | --- |
| **E06-M1 — Log estruturado de edição retroativa (`transaction_retroactive_edit`)** | Evento em log a cada mutação efetiva (não no-op) com `tx_id`, `invoice_month`, `old_status`, `new_status`, `category_changed=<true/false>`, `old_category` e `new_category` — **sem** descrição do estabelecimento, valor monetário individual nem credenciais (`E06-INV-1`). | Logs do serviço no Railway, conferidos pelo Bruno após 2 semanas. | `E06-KR-1`, `E06-KR-3` |
| **E06-M2 — Auditoria de integridade pós-edição e re-sync** | Conferência no PostgreSQL (campos `reviewed_at`, `suggested_category`, `category_name`, `review_status`) após ciclos subsequentes do Meu Pluggy e cruzamento com o log `cycle_reconciliation` (`E05-M3`) e o relatório Telegram (07h/22h ou sob demanda). | PostgreSQL + logs do Railway, conferidos pelo Bruno após 2 semanas. | `E06-KR-2` |

## Seams

```mermaid
sequenceDiagram
    participant Bruno as Bruno (Celular)
    participant Web as Shell Web (/transacoes)
    participant API as API Transações (/api/transactions*)
    participant DB as PostgreSQL (Railway)
    participant Sync as Sync Pluggy (sync_service)
    participant Intel as Motor Burn-Rate & Telegram

    Bruno->>Web: Abre aba "Transações" (/transacoes)
    Web-->>Bruno: HTML SSR limpo (sem transações embutidas)
    Web->>API: GET /api/transactions (X-API-Key + filtros)
    API->>DB: Consulta transações Pluggy revisadas + faturas disponíveis
    DB-->>API: Registros confirmada/ignorada + lista YYYY-MM
    API-->>Web: JSON estruturado (categorias fixas, faturas, itens)
    Web-->>Bruno: Lista filtrável mobile-first

    Bruno->>Web: Troca categoria ou alterna confirmada <-> ignorada
    Web->>API: PATCH /api/transactions/{id} (X-API-Key)
    API->>DB: Valida Pluggy + revisada; atualiza category_name/review_status + reviewed_at UTC
    Note over API,DB: suggested_category permanece imutável; registra transaction_retroactive_edit
    DB-->>API: Commit atômico
    API-->>Web: Item atualizado (200 OK)
    Web-->>Bruno: Feedback de sucesso na tela

    Note over Sync,DB: Varreduras futuras (:30 e 07h/22h BRT)
    Sync->>DB: Re-sync Pluggy (nunca sobrescreve confirmada/ignorada)

    Note over Intel,DB: Próximo ciclo 07h/22h BRT ou POST /api/reports/telegram
    Intel->>DB: Lê transações confirmada (centavos assinados) do ciclo atual BRT
    Intel-->>Bruno: Relatório burn-down já refletindo a edição retroativa
```

| Integração / Fronteira | O que este épico precisa ou oferece | Responsável | Comportamento se indisponível |
| --- | --- | --- | --- |
| **Shell web compartilhado (`src/app/api/web_shell.py`)** | Evolui a barra superior de 2 para 3 abas (`Revisão`, `Transações`, `Limites`), reutilizando tokens visuais dark/mobile-first, banner de feedback e gerenciamento de `X-API-Key` em `localStorage`. | Aplicação atual (`rel_gastos_organizze`) | Sem dependência externa; falha de carregamento da API exibe estado de erro amigável sem quebrar as demais abas. |
| **Fila de revisão (`src/app/api/reviews.py` / `/revisao`)** | Mantida intacta para transações `pendente`; `POST /api/reviews/batch` preserva integralmente sua semântica de `409 Conflict` para mutações conflitantes. | Aplicação atual (`rel_gastos_organizze`) | Continua operando independentemente de `/transacoes`. |
| **Página `/limites` e `FALLBACK_LIMITS`** | Fonte única das 17 chaves fixas de categorias compartilhada nos filtros e no seletor de edição retroativa. | Aplicação atual (`src/app/services/intel_service.py`) | Fallback interno em código garante disponibilidade mesmo se a tabela de limites estiver vazia. |
| **Motor de sync Pluggy (`src/app/services/sync_service.py`)** | Continua preservando `category_name` e `review_status` de qualquer registro `confirmada` ou `ignorada` (inclusive parcelas projetadas promovidas no fechamento) sem sobrescrever edições retroativas. | Aplicação atual (`rel_gastos_organizze`) | Indisponibilidade da API Meu Pluggy não impede consulta nem edição retroativa sobre dados já persistidos no PostgreSQL. |
| **Motor de burn-rate e Telegram (`intel_service.py` / `reports.py`)** | Consome automaticamente o estado atualizado de `review_status == "confirmada"`, `category_name` e `amount_cents` assinados no próximo ciclo 07h/22h BRT ou em `POST /api/reports/telegram`. | Aplicação atual (`rel_gastos_organizze`) | Edição retroativa é persistida normalmente no PostgreSQL mesmo se o CallMeBot estiver indisponível no momento. |
| **PostgreSQL (Railway)** | Persistência e filtragem das transações revisadas (aproveitando índices existentes em `review_status`, `invoice_date` e `card_key`). | Infraestrutura Railway (Bruno) | Operações de leitura/edição retornam erro explícito (`500`) com rollback atômico sem gravação parcial. |
| **Webhook Apple Wallet (`/api/webhooks/transactions`)** | Mantido isolado; registros `source="webhook"` nunca são exibidos nem editáveis em `/transacoes`. | Aplicação atual (estacionado) | Sem impacto no épico E06. |

## Changes to the parent

Alterações recomendadas para sincronização no [PRD pai](../prd-v1/prd-v1.md) e na [Iniciativa](../initiative-rel-gastos-organizze.md) (não aplicadas diretamente neste arquivo; a adoção na árvore de tickets fica sob responsabilidade da Sofia / `bmad-agent-po`):

1. **PRD pai (`prd-v1.md` — futura `v1.3`):**
   - **Seção 1 (Visão Geral) e Seção 2 (Objetivos):** Adicionar `/transacoes` como 3ª página web mobile-first ao lado de `/revisao` e `/limites`, habilitando consulta filtrada e edição retroativa de transações revisadas.
   - **Seção 3.2 (Jornadas):** Estender o fluxo web para incluir consulta por nome/categoria/fatura/cartão e correção retroativa (`categoria` e `confirmada ↔ ignorada`) refletida imediatamente no burn-rate e no relatório sob demanda.
   - **Seção 4 (Requisitos Funcionais):** Registrar novo requisito derivado do `E06` para consulta filtrada e edição retroativa controlada de transações Pluggy revisadas.
   - **Seção 8 (Regras de Negócio):** Esclarecer a distinção entre imutabilidade frente ao sync automático do Meu Pluggy (sempre preservada) e edição retroativa manual explícita pelo Bruno em `/transacoes` (com preservação de `suggested_category`).
2. **Iniciativa (`initiative-rel-gastos-organizze.md`):**
   - Adicionar `prd-epic-historico-transacoes.md` em `sources` e `References`.
   - Adicionar requisito `R18 (E06 / prd-epic-historico-transacoes)` preservando `R1..R17` sem renumeração.
   - Registrar em `Notes` o item estacionado de alta prioridade para o próximo épico: **E07 — Visão dupla de fatura nos dias 9 e 10** (`E06-OQ-1`).

## Chunky story slice map

Fatiamento proposto em **2 stories verticais coesas de ponta a ponta** (cada fatia entrega valor real utilizável no celular com API + UI + segurança + testes, sem separar camadas horizontais):

1. **E06-S1 — Navegação em 3 abas e consulta filtrada de transações revisadas (`/transacoes`)**
   - *Resultado:* Evolui o shell mobile-first compartilhado para 3 abas (`Revisão`, `Transações`, `Limites`), entrega a rota `GET /transacoes` (HTML SSR sem dados embutidos, reutilizando `X-API-Key` via `localStorage`) e o endpoint autenticado de consulta de transações Pluggy revisadas (`confirmada` e `ignorada`, isolando `pendente` e `webhook`) com lista dinâmica de faturas existentes, seleção padrão inteligente pelo ciclo atual em BRT, filtros combináveis (nome/descrição, categoria das 17 fixas, fatura `YYYY-MM`, cartão `Santander AA`/`Itaú Azul` e recorte de status revisado), paginação/limite controlado e cards legíveis destacando estornos, parcelas e status `ignorada`.
   - *Jornadas cobertas:* `E06-UJ-1` (passos 1–4) + fluxos alternativos de virada de ciclo sem revisadas e validação de chave/parâmetros.
2. **E06-S2 — Edição retroativa de categoria e status (`confirmada ↔ ignorada`) com reflexo no burn-rate**
   - *Resultado:* Entrega o endpoint dedicado autenticado de atualização retroativa de transações revisadas e os controles interativos mobile-first nos cards de `/transacoes` para trocar a categoria entre as 17 chaves fixas e alternar o status (`confirmada ↔ ignorada`, incluindo restauração de ignoradas com categoria válida), atualizando `reviewed_at` em UTC, mantendo `suggested_category` estritamente imutável e `POST /api/reviews/batch` intacto, garantindo reflexo imediato em `intel_service` / Telegram (inclusive para estornos negativos) e proteção contra sobrescrita em re-syncs futuros do Meu Pluggy, com log seguro `transaction_retroactive_edit` e cobertura de testes de ponta a ponta.
   - *Jornadas cobertas:* `E06-UJ-2` (passos 1–4) + fluxos alternativos de restauração de ignorada, estorno reclassificado/ignorado, reenvio idempotente/duplo clique e proteção contra sobrescrita no re-sync Pluggy.

### Matriz de 100% de cobertura (FRs e Instrumentação)

| Requisito / Medida | Handle | Story dona |
| --- | --- | --- |
| `E06-FR-01` | Terceira aba `/transacoes` no shell mobile-first compartilhado | `E06-S1` |
| `E06-FR-02` | Listagem exclusiva de transações Pluggy revisadas | `E06-S1` |
| `E06-FR-03` | Filtros combináveis obrigatórios (nome, categoria, fatura e cartão) | `E06-S1` |
| `E06-FR-04` | Acessibilidade e filtro explícito para transações `confirmada` e `ignorada` | `E06-S1` |
| `E06-FR-05` | Alteração retroativa de categoria entre as 17 chaves fixas | `E06-S2` |
| `E06-FR-06` | Alternância retroativa de status (`confirmada ↔ ignorada`) | `E06-S2` |
| `E06-FR-07` | Reflexo imediato no burn-rate/Telegram e proteção frente a re-syncs do Meu Pluggy | `E06-S2` |
| `E06-FR-08` | Autenticação `X-API-Key`, validação estrita e erros seguros | `E06-S1` |
| `E06-M1` | Log estruturado de edição retroativa (`transaction_retroactive_edit`) | `E06-S2` |
| `E06-M2` | Auditoria de integridade pós-edição e re-sync | `E06-S2` |

## Open questions

- **E06-OQ-1 — Próximo épico já priorizado (`E07`): Visão dupla de fatura nos dias 9 e 10** *(Dono: Bruno · Quando: próximo épico imediato `E07` · Bloqueia: nenhum FR do E06)* — Embora o ciclo do cartão vire no dia 11, na prática apenas compras realizadas até o fim do dia 8 entram na fatura do mês corrente; a partir do dia 9, Bruno precisa visualizar a fatura do mês seguinte junto com a fatura do mês atual durante os dias 9 e 10 (avaliando impacto no cálculo de burn-rate, no relatório do Telegram e nas telas web). Explicitamente fora de escopo do `E06` e registrado como prioridade imediata do `E07`.
- **E06-OQ-2 — Totalizador dinâmico agregado de filtros em `/transacoes`** *(Resolvida em 2026-12-10 após validação real pelo Bruno)* — Adotado e entregue em `GET /api/transactions` (`total_amount_cents` em centavos inteiros assinados sobre todo o recorte filtrado, sem `abs()`) e na barra `.filtered-total-bar` de `/transacoes` (somando apenas `confirmada` na visão `Todas revisadas`/`Confirmadas` e somando `ignorada` na visão `Ignoradas`, com atualização imediata em edições inline).
- **E06-OQ-3 — Paginação vs. rolagem incremental em históricos longos** *(Dono: Winston / Amelia no design técnico do `E06` · Quando: arquitetura / implementação da `E06-S1` · Bloqueia: nenhum FR do E06)* — Definir o tamanho padrão de página (ex.: 50 ou 100 itens por requisição com cursor/offset simples e botão "Carregar mais") para garantir resposta rápida no celular conforme o volume de meses acumulados no PostgreSQL crescer.
