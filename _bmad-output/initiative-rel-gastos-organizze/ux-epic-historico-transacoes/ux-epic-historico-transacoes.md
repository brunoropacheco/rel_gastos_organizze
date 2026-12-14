---
title: "Epic UX Design — Consulta e Edição Retroativa de Transações (E06)"
template: ux-epic
version: 1.0.0
status: final
created: "2026-12-07"
updated: "2026-12-07"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/ux-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md
  - src/app/api/web_shell.py
  - src/app/services/intel_service.py
  - src/app/services/pluggy_categories.py
---

# Epic UX Design — Consulta e Edição Retroativa de Transações (E06)

## Table of Contents

- [Context and inherited system](#context-and-inherited-system) — origem no PRD E06, sistema visual herdado de E05 e fronteiras de escopo
- [Screens and IA](#screens-and-ia) — evolução da barra de navegação para 3 abas e arquitetura de `/transacoes`
- [Wireframes mobile-first](#wireframes-mobile-first) — leiautes ASCII em `390px` (populado, edição inline, desbloqueio e vazios)
- [Flows and journeys](#flows-and-journeys) — consulta filtrada (`E06-UJ-1`), edição retroativa inline (`E06-UJ-2`) e fluxos alternativos
- [States and edge cases](#states-and-edge-cases) — matriz completa de estados e recuperação de erros
- [Interaction map](#interaction-map) — gatilhos, ações, concorrência por card e rollback visual
- [Component and visual deltas](#component-and-visual-deltas) — resumo das extensões sobre o tema Dark Slate de E05
- [Accessibility and contrast](#accessibility-and-contrast) — ergonomia `360px`–`430px`, contraste dark mode e semântica acessível
- [Requirements traceability](#requirements-traceability) — cobertura 100% de `E06-FR-01` a `E06-FR-08`
- [Out of scope and deferred](#out-of-scope-and-deferred) — fronteiras explícitas (`E06-OQ-2` e `E07`)

## Context and inherited system

- **Épico de origem:** [Epic PRD — Consulta e Edição Retroativa de Transações](../prd-epic-historico-transacoes/prd-epic-historico-transacoes.md) (`v1.0.0`), cobrindo `E06-FR-01` a `E06-FR-08`, jornadas `E06-UJ-1` e `E06-UJ-2` e invariantes `E06-INV-1` a `E06-INV-5`.
- **Sistema visual herdado (E05):** Estende diretamente o tema escuro utilitário Dark Slate consolidado em [ux-epic-migracao-meu-pluggy/DESIGN.md](../ux-epic-migracao-meu-pluggy/DESIGN.md) e [ux-epic-migracao-meu-pluggy/EXPERIENCE.md](../ux-epic-migracao-meu-pluggy/EXPERIENCE.md), implementado em [web_shell.py](../../../src/app/api/web_shell.py) sem dependências externas (CSS/JS inline, zero CDN).
- **Contratos deste épico:**
  - [DESIGN.md](./DESIGN.md) — delta de tokens e especificações de componentes para barra de 3 abas, painel de filtros combináveis, badges de status/projetada e edição retroativa inline (sem reescrever o sistema base).
  - [EXPERIENCE.md](./EXPERIENCE.md) — fluxos detalhados passo a passo, keyframes, tabela completa de microcopy exata em PT-BR e regras de feedback/erro.
- **Princípio orientador:** Localizar e corrigir uma transação revisada no celular em **<= 20 segundos** (`E06-KR-1`), sem abrir modais pesados, sem perder filtros nem posição de rolagem após salvar, mantendo `/revisao` limpa e focada apenas nas transações `pendente`.

## Screens and IA

### Evolução da barra de navegação compartilhada (`.top-nav`)

A barra fixa no topo de [web_shell.py](../../../src/app/api/web_shell.py) evolui de 2 colunas (`1fr 1fr`) para **3 colunas iguais (`1fr 1fr 1fr`)** em todas as páginas web (`/revisao`, `/transacoes` e `/limites`):

| Ordem | Aba | Rota | Badge / Indicador | Propósito |
| --- | --- | --- | --- | --- |
| 1 | `Revisão` | `/revisao` | `#pending-badge` numérico (oculto quando `0`) | Fila diária exclusiva de transações `pendente` + disparo sob demanda no Telegram |
| 2 | `Transações` | `/transacoes` | Nenhum | Consulta filtrada do histórico revisado (`confirmada` e `ignorada`) + edição retroativa inline |
| 3 | `Limites` | `/limites` | Nenhum | Edição dos tetos mensais das 17 categorias fixas |

- **Ordem escolhida:** `Revisão` → `Transações` → `Limites` segue a frequência real de uso do Bruno no celular (revisão diária primeiro, consulta/correção eventual no centro, ajuste mensal de tetos à direita).
- **Responsividade `360px`–`430px`:** Em `360px`, cada aba dispõe de `120px` de largura. Com `min-height: 48px`, `padding: 0 6px`, `gap: 5px` e `font-size: 0.86rem` em `< 420px` (`0.94rem` em `>= 420px`), os três rótulos (`Revisão 12`, `Transações`, `Limites`) cabem em linha única sem quebra de linha nem overflow horizontal.

### Arquitetura da tela `/transacoes`

| Zona | Posição | Conteúdo e regras |
| --- | --- | --- |
| **Barra de Abas (`.top-nav`)** | Fixa no topo (`sticky`, `z-index: 30`) | Aba `Transações` ativa (`aria-current="page"`, fundo `--accent-tint`, borda inferior `--accent-primary`). |
| **Cabeçalho (`.screen-header`)** | Topo do `<main>` | Título `Transações`, subtítulo curto e link discreto `Trocar chave` à direita (visível apenas quando desbloqueado). |
| **Banner de Feedback (`#feedback`)** | Abaixo do cabeçalho | `role="alert"`; exibe confirmações de edição, avisos quando item sai do filtro atual e erros de API/rede. |
| **Painel de Desbloqueio (`.unlock-card`)** | Substitui filtros e lista quando bloqueado | Padrão idêntico ao `/revisao`: sem transações no SSR (`E06-INV-1`), input de `X-API-Key` + checkbox `"Lembrar neste aparelho"` (`localStorage` `copiloto_api_key`). |
| **Painel de Filtros (`.filter-panel`)** | Acima da lista (quando desbloqueado) | Busca por descrição + grid 2 colunas (`Fatura` \| `Cartão`) + `Categoria` (100%) + controle segmentado `Status` (`Todas revisadas` \| `Confirmadas` \| `Ignoradas`). |
| **Barra de Resultados (`.results-bar`)** | Entre filtros e lista | Contador discreto (`"12 transações"` ou `"Mostrando 50 de 134 transações"`) à esquerda + botão `"Limpar filtros"` à direita (somente quando há filtro ativo diferente do padrão). **Sem totalizador monetário agregado (`E06-OQ-2`).** |
| **Lista de Cards (`.tx-list`)** | Corpo principal | Cards mobile-first ordenados por `date DESC, id DESC`, com edição retroativa inline por item e botão `"Carregar mais transações"` ao fim quando houver páginas adicionais. |

> **Decisão estrutural — sem rodapé fixo (`sticky-footer`):** Diferente de `/revisao` e `/limites` (que operam em lote), `/transacoes` realiza edições pontuais e imediatas por item (`PATCH /api/transactions/{id}`). Remover o rodapé fixo libera ~160px preciosos de área útil na tela de celular para visualizar mais transações e filtros simultaneamente.

## Wireframes mobile-first

Referência de largura `390px` (comportamento íntegro de `360px` a `430px` e centralizado em `max-width: 680px` no desktop).

### 1. Tela `/transacoes` — Estado populado padrão (`Confirmada`, `Estorno`, `Projetada` e `Ignorada`)

```text
+------------------------------------------+
| [ Revisão (3) ] [■ Transações ■] [Limites]|  <- 3 colunas iguais (48px)
+------------------------------------------+
| Transações                 [Trocar chave]|
| Consulte lançamentos revisados e corrija |
| categoria ou status quando precisar.     |
|                                          |
| +--------------------------------------+ |
| | [🔍 Buscar estabelecimento...    × ] | |  <- input[type="search"] 44px
| |                                      | |
| | Fatura              Cartão           | |
| | [2026-12 (Atual) ▾] [Todos os car. ▾]| |  <- grid 1fr 1fr, 44px
| |                                      | |
| | Categoria                            | |
| | [Todas as categorias              ▾] | |  <- 100% largura, 44px
| |                                      | |
| | [■ Todas revisadas ■|Confirm.|Ignor.]| |  <- segmented 44px
| +--------------------------------------+ |
|                                          |
| 12 transações            Limpar filtros  |  <- só contagem, SEM R$ total
|                                          |
| +--------------------------------------+ |  <- Card Confirmada (compra)
| | [Santander AA] 06/12 · Fat. 2026-12  | |
| | [2/6] [Projetada] [Confirmada]       | |
| |                              R$ 89,90| |
| | AMAZON BR*PARCELADO                  | |
| | [ compras                 ▾][Ignorar]| |  <- select 44px + btn 44px
| +--------------------------------------+ |
|                                          |
| +--------------------------------------+ |  <- Card Confirmada (estorno)
| | [Itaú Azul] 04/12 · Fat. 2026-12     | |
| | [Estorno] [Confirmada]               | |
| |                             -R$ 45,00| |  <- verde (--success-text)
| | ESTORNO IFOOD *PEDIDO                | |
| | [ delivery                ▾][Ignorar]| |
| +--------------------------------------+ |
|                                          |
| +--------------------------------------+ |  <- Card Ignorada (atenuada)
| | [Santander AA] 02/12 · Fat. 2026-12  | |
| | [Ignorada]                           | |  <- badge vermelho suave
| |                            ~~R$ 150~~| |  <- valor tachado e atenuado
| | PAGAMENTO FATURA ANTERIOR            | |
| | Sugestão original: outros            | |  <- pista sutil só se fallback
| | [ outros                 ▾][Restaurar]| | <- 1 toque restaura confirmada
| +--------------------------------------+ |
|                                          |
| [      Carregar mais transações        ] |  <- exibido se has_more == true
+------------------------------------------+
```

### 2. Card em edição inline (*dirty* → `Salvando...` → `Salvo`)

```text
Estado A: Bruno alterou o <select> de "compras" para "alimentacao_casa"
+------------------------------------------+  <- borda --warning-text
| [Santander AA] 06/12 · Fat. 2026-12      |
| [Confirmada] [Alterada]        R$ 248,50 |
| CARREFOUR BAIRRO                         |
| [ alimentacao_casa                    ▾ ]|  <- select 100% (não encolhe)
| [   Salvar categoria   ] [  Cancelar  ]  |  <- ações inline 44px
+------------------------------------------+

Estado B: Durante PATCH /api/transactions/{id} (apenas este card travado)
+------------------------------------------+
| [Santander AA] 06/12 · Fat. 2026-12      |
| [Confirmada]                   R$ 248,50 |
| CARREFOUR BAIRRO                         |
| [ alimentacao_casa (disabled)         ▾ ]|
| [     Salvando...      ] [  Cancelar  ]  |  <- botões disabled
+------------------------------------------+

Estado C: Card ignorado com categoria alterada antes de decidir
+------------------------------------------+  <- borda --warning-text
| [Santander AA] 02/12 · Fat. 2026-12      |
| [Ignorada] [Alterada]        ~~R$ 150~~  |
| PAGAMENTO ANTERIOR                       |
| [ casa                                ▾ ]|
| [ Restaurar como casa  ] [Salvar ignor.] |  <- cobre ignorada->confirmada
|                          [  Cancelar  ]  |     e ignorada->ignorada
+------------------------------------------+
```

### 3. Estados de desbloqueio e listas vazias

```text
Desbloqueio inicial (sem chave em localStorage)   Lista vazia global (0 revisadas no banco)
+------------------------------------------+      +------------------------------------------+
| Informe sua chave de acesso para         |      |                  (i)                     |
| carregar as transações                   |      | Nenhuma transação revisada ainda.        |
|                                          |      | Confirme ou ignore lançamentos na aba    |
| Suas transações só são carregadas após   |      | Revisão para vê-los neste histórico.     |
| validar a chave de acesso.               |      |                                          |
|                                          |      |          [  Ir para Revisão  ]           |
| Chave de acesso   [✓] Lembrar neste ap.  |      +------------------------------------------+
| [ ••••••••••••••••                     ] |
|                                          |      Lista vazia pós-filtro
| [         Carregar transações          ] |      +------------------------------------------+
+------------------------------------------+      |                  (🔍)                    |
                                                  | Nenhuma transação encontrada.            |
                                                  | Tente ajustar ou limpar os filtros       |
                                                  | aplicados acima.                         |
                                                  |                                          |
                                                  |          [   Limpar filtros   ]          |
                                                  +------------------------------------------+
```

## Flows and journeys

Os fluxos detalhados passo a passo e a microcopy exata vivem em [EXPERIENCE.md](./EXPERIENCE.md). Resumo operacional:

1. **`E06-UJ-1` — Consulta filtrada de transações revisadas:**
   - Bruno toca na aba `Transações` (`/transacoes`).
   - O shell verifica `localStorage.getItem('copiloto_api_key')`. Se ausente, exibe `.unlock-card`. Se presente, chama `GET /api/transactions` enviando `X-API-Key`.
   - A resposta entrega a lista de faturas `YYYY-MM` disponíveis no PostgreSQL, as 17 categorias fixas, a fatura padrão aplicada (ciclo atual em BRT, ou a fatura mais recente com itens revisados se o ciclo atual ainda não tiver revisadas, ou `"Todas as faturas"` se não houver nenhuma) e a primeira página de itens (`limit=50`).
   - Bruno combina livremente busca textual (debounce `300ms` ou `Enter`), fatura, cartão, categoria e status revisado (`Todas revisadas` / `Confirmadas` / `Ignoradas`) — todos em lógica `AND`.
   - A lista atualiza mantendo os filtros no topo e exibindo a contagem exata de resultados (sem totalizador monetário).
2. **`E06-UJ-2` — Edição retroativa inline (categoria e status `confirmada ↔ ignorada`):**
   - **Trocar categoria:** Bruno altera o `<select>` do card → card entra em estado *dirty* revelando `Salvar categoria` e `Cancelar` → toca em `Salvar categoria` → apenas esse card entra em `Salvando...` → `PATCH /api/transactions/{id}` persiste `category_name` e atualiza `reviewed_at` preservando `suggested_category` → card atualiza in-place sem perder filtros nem posição de rolagem, com badge temporário `Salvo` e banner verde.
   - **Ignorar transação (`confirmada → ignorada`):** Bruno toca em `Ignorar` → card trava em `Salvando...` → `PATCH /api/transactions/{id}` atualiza `review_status = "ignorada"` → card muda para visual atenuado/valor tachado com badge `Ignorada` e botão `Restaurar` (ou sai da visão filtrada se o filtro estiver em `Confirmadas`, exibindo aviso claro no banner).
   - **Restaurar transação (`ignorada → confirmada`):** Bruno confere (ou altera) a categoria no `<select>` já preenchido com categoria válida das 17 chaves → toca em `Restaurar` → `PATCH /api/transactions/{id}` envia `review_status = "confirmada"` + `category_name` escolhida → card retorna ao visual ativo com badge `Confirmada` e passa a compor o burn-rate imediatamente.
3. **Fluxos alternativos cobertos:**
   - Reclassificação ou descarte/restauração de **estorno negativo (`amount_cents < 0`)** preservando sinal `-R$` em verde (`--success-text`) quando confirmada e tachado atenuado quando ignorada.
   - Edição de **parcela projetada (`is_projected == true`)** do Santander AA mantendo o selo `Projetada` e preservando a decisão no fechamento da fatura.
   - Re-consulta paginada via **`Carregar mais transações`** anexando itens sem resetar scroll.
   - Reautenticação limpa caso a chave seja alterada/invalidada (`Trocar chave` ou resposta `401`/`403`).

## States and edge cases

| Estado | Gatilho | Comportamento visual e de dados |
| --- | --- | --- |
| **Bloqueado (sem chave)** | Primeira visita sem `copiloto_api_key` no `localStorage` ou após clique em `Trocar chave` | Oculta filtros e lista; exibe `.unlock-card` sem nenhum dado financeiro no HTML SSR (`E06-INV-1`). |
| **Erro de autenticação (`401`/`403`) na leitura** | Chave inválida no `GET /api/transactions` | Retorna/mantém `.unlock-card`, destaca input com `.invalid`, foca campo e exibe banner vermelho. |
| **Carregando inicial** | Primeira chamada `GET /api/transactions` após desbloqueio | Exibe 4 `.skeleton-card` pulsantes na área de conteúdo enquanto faturas e primeira página chegam. |
| **Carregando pós-filtro** | Alteração de busca, fatura, cartão, categoria ou status | Mantém o `.filter-panel` montado (nunca perde foco do input de busca), exibe texto `"Atualizando lista..."` na `.results-bar` e skeletons na `.tx-list`. Requisições anteriores são descartadas por controle de sequência (`requestSeq`) contra race condition. |
| **Lista populada** | `items.length > 0` | Renderiza cards com todos os metadados (`E06-FR-02`), contador numérico sem soma monetária e `"Limpar filtros"` apenas quando algum filtro diferir do padrão. |
| **Card alterado (*dirty*)** | Usuário muda `<select>` de categoria sem ter salvo ainda | Borda do card em `--warning-text`, pill `Alterada`, revela barra de confirmação inline (`Salvar categoria` + `Cancelar`; em `ignorada`, `Restaurar com esta categoria` + `Salvar ignorada` + `Cancelar`). |
| **Card salvando (`PATCH`)** | Clique em `Salvar categoria`, `Ignorar` ou `Restaurar` | Trava apenas o card em edição (`disabled` em select e botões, rótulo `Salvando...`), bloqueando duplo clique (`savingIds`). |
| **Sucesso pós-edição (card permanece na lista)** | `PATCH` retorna `200 OK` e item ainda casa com filtros ativos | Atualiza estado local do card in-place, limpa estado *dirty*, exibe pill discreto `Salvo` por 3 s e banner verde no `#feedback`, mantendo scroll intacto. |
| **Sucesso pós-edição (card sai do filtro ativo)** | `PATCH` retorna `200 OK`, mas novo status/categoria não casa com o filtro atual | Remove o card da lista visível, decrementa contagem na `.results-bar` e mostra banner verde explicativo (ex.: `"Movida para Ignoradas (oculta pelo filtro atual)."`). |
| **Erro pós-edição (`401`/`403`, `404`, `409`, `422`, `500`/rede)** | Falha no `PATCH /api/transactions/{id}` | **Reverte imediatamente** o estado visual do card para o último estado persistido confirmado pelo servidor, libera os controles do card e exibe banner vermelho específico no `#feedback` (em `401`/`403`, exibe também ação rápida `Informar chave` para reautenticar). |
| **Lista vazia global** | `total_reviewed == 0` (nenhuma transação revisada no banco) | Oculta ou mantém filtros desabilitados e exibe `.empty-state` com CTA `.link-btn` `"Ir para Revisão"` (`/revisao`). |
| **Lista vazia pós-filtro** | `items.length == 0` com filtros ativos (existem revisadas no banco) | Mantém `.filter-panel` visível para ajuste imediato e exibe `.empty-state` com botão `"Limpar filtros"`. |
| **Paginação (`has_more`)** | Resposta indica mais registros além dos exibidos | Botão `"Carregar mais transações"` no final da lista → `"Carregando mais..."` durante o fetch; em erro de rede, mantém os itens já carregados e mostra banner vermelho permitindo nova tentativa. |
| **Erro de rede / `500` na carga inicial** | Falha de rede ou HTTP `500` no `GET /api/transactions` | Banner vermelho + card discreto com botão `"Tentar novamente"`. |

## Interaction map

| Elemento / Controle | Evento | Comportamento exato | Proteção / Regra |
| --- | --- | --- | --- |
| Abas `.top-nav` (`Revisão`, `Transações`, `Limites`) | `click` | Navegação direta entre rotas SSR (`/revisao`, `/transacoes`, `/limites`) compartilhando `localStorage` (`copiloto_api_key`). | Sem modal bloqueante; estado da chave mantido entre abas. |
| Input `Buscar estabelecimento...` | `input` / `Enter` / clique em `×` | Debounce de `300ms` no `input` (imediato em `Enter` ou botão limpar `×`), aplica `trim()` e dispara `GET /api/transactions` reiniciando `offset=0`. | `requestSeq` descarta respostas fora de ordem; foco nunca perdido. |
| `<select>` `Fatura`, `Cartão`, `Categoria` | `change` | Atualiza filtro e dispara `GET /api/transactions` imediatamente com `offset=0`. | Combinação sempre em lógica `AND`. |
| Segmented `Status` (`Todas revisadas` \| `Confirmadas` \| `Ignoradas`) | `click` / teclado (`Space`/`Enter`) | Atualiza `aria-pressed="true"`, define filtro `status` (`all` / `confirmada` / `ignorada`) e refaz `GET /api/transactions` (`offset=0`). | Nunca oferece opção `pendente`. |
| Botão `Limpar filtros` | `click` | Restaura busca (`""`), fatura (padrão inteligente inicial), cartão (`""`), categoria (`""`) e status (`all`), recarregando `offset=0`. | Visível somente quando algum filtro difere do padrão. |
| `<select>` de categoria no card | `change` | Compara com `tx.persisted_category`: se diferente, entra em estado *dirty* exibindo barra de ação inline; se voltar ao valor salvo, sai do estado *dirty*. | `font-size: 16px` no mobile; lista exata das 17 chaves em ordem alfabética. |
| Botão `Salvar categoria` (card `confirmada`) | `click` | Trava card (`savingIds`), envia `PATCH /api/transactions/{id}` com `{ category_name }`. | Em erro, reverte select para `tx.persisted_category` e mostra banner vermelho. |
| Botão `Cancelar` (card *dirty*) | `click` | Restaura `<select>` para `tx.persisted_category` e fecha a barra inline sem chamar a API. | Zero chamada HTTP. |
| Botão `Ignorar` (card `confirmada`) | `click` | Trava card (`savingIds`), envia `PATCH /api/transactions/{id}` com `{ review_status: "ignorada" }`. | Sem confirmação modal (ação 100% reversível via `Restaurar`). Reverte visual em caso de falha. |
| Botão `Restaurar` (card `ignorada`) | `click` | Trava card (`savingIds`), envia `PATCH /api/transactions/{id}` com `{ review_status: "confirmada", category_name: select.value }`. | Garante categoria válida dentre as 17 chaves fixas; reverte visual em caso de falha. |
| Botão `Salvar ignorada` (card `ignorada` *dirty*) | `click` | Trava card (`savingIds`), envia `PATCH /api/transactions/{id}` com `{ review_status: "ignorada", category_name: select.value }`. | Cobre transição `ignorada → ignorada` sem forçar restauração. |
| Botão `Carregar mais transações` | `click` | Incrementa `offset` (`offset += limit`), desabilita botão (`Carregando mais...`) e anexa novos itens preservando scroll. | Trava `isLoadingMore` contra duplo clique. |
| Botão `Trocar chave` | `click` | Limpa chave da sessão em memória (preservando opção do usuário de desmarcar "Lembrar") e exibe `.unlock-card`. | Nunca loga nem expõe a chave na URL ou no DOM em texto plano. |

## Component and visual deltas

Todos os tokens base (`--bg-canvas`, `--surface-card`, `--surface-inset`, `--accent-primary`, `--card-santander-*`, `--card-itau-*`, `--success-*`, `--warning-*`, `--danger-*`) são integralmente herdados de [ux-epic-migracao-meu-pluggy/DESIGN.md](../ux-epic-migracao-meu-pluggy/DESIGN.md). As extensões documentadas em [DESIGN.md](./DESIGN.md) adicionam apenas o necessário para `/transacoes`:

- `.top-nav` evoluído para **3 colunas iguais** (`1fr 1fr 1fr`) com ajuste fino de tipografia e padding para `360px`–`430px`.
- `.filter-panel` em `--surface-card` com borda `--border-default`, contendo busca com botão limpar, grid 2 colunas (`Fatura` \| `Cartão`), `Categoria` 100% e `.segmented-control` para `Status`.
- Pills dedicados: `.pill-projected` (`Projetada`), `.pill-status-confirmed` (`Confirmada`), `.pill-status-ignored` (`Ignorada`) e `.pill-saved` (`Salvo`, transitório).
- Tratamento visual do card ignorado no histórico (`.tx-card.status-ignored`): borda esquerda de destaque sutil em `--danger-text`, metadados/descrição em opacidade legível (`0.82`), valor em `--ink-secondary` com `line-through` e controles interativos em opacidade `1` (garantindo que `Restaurar` seja sempre nítido e fácil de tocar).
- Controles inline `.tx-dirty-actions`, `.btn-restore` e `.btn-load-more` respeitando o piso de `>= 44px` de altura e `font-size: 16px` nos inputs/selects.

## Accessibility and contrast

- **Alvos de toque mobile-first (`360px`–`430px`):**
  - Abas `.nav-tab`: `min-height: 48px`.
  - Todos os `<input>`, `<select>`, chips do segmented control, botões `Ignorar`, `Restaurar`, `Salvar categoria`, `Cancelar` e `Carregar mais transações`: `min-height: 44px`.
  - Botão limpar busca (`×`) dentro do campo de pesquisa: área clicável `40px × 40px` centralizada verticalmente nos `44px` do input.
- **Prevenção de auto-zoom no Safari iOS:** Todos os `<input>` (`search`, `password`) e `<select>` (filtros e cards) usam obrigatoriamente `font-size: 16px`.
- **Contraste em dark mode (verificado contra WCAG AA >= 4.5:1 para texto normal e >= 3:1 para componentes/texto grande):**
  - `--ink-primary` (`#F8FAFC`) sobre `--bg-canvas` (`#0F172A`) e `--surface-inset` (`#141E33`): `> 15:1`.
  - `--ink-secondary` (`#94A3B8`) sobre `--surface-card` (`#1E293B`) e `--surface-inset` (`#141E33`): `>= 5.3:1`.
  - `--success-text` (`#4ADE80`) sobre `--success-bg` (`#112B25`): `~8.7:1`.
  - `--danger-text` (`#F87171`) sobre `--danger-bg` (`#2D1821`): `~5.8:1`.
  - `--warning-text` (`#FBBF24`) sobre `--warning-bg` (`#2A2315`): `~9.1:1`.
  - `--accent-primary` (`#38BDF8`) sobre `--accent-tint` (`#132B3E`): `~7.1:1`.
  - Card ignorado usa opacidade `0.82` apenas no bloco de leitura (não no card inteiro como `0.55` em `/revisao`) para manter contraste `>= 4.5:1` na descrição e `100%` nos controles de restauração.
- **Semântica e leitores de tela:**
  - `aria-current="page"` na aba ativa em `.top-nav`.
  - `<label>` explícito ou `aria-label` em todos os filtros e em cada `<select>` de categoria (`"Categoria para <descrição>"`).
  - Grupo de status com `role="group" aria-label="Filtrar por status revisado"` e `aria-pressed="true|false"` em cada botão.
  - `#feedback` com `role="alert"` e `.results-bar` com `aria-live="polite"`.
  - Valores monetários, datas e parcelas com `font-variant-numeric: tabular-nums`.

## Requirements traceability

| Requisito PRD | Cobertura UX neste épico | Onde está especificado |
| --- | --- | --- |
| `E06-FR-01` | Evolução de `.top-nav` para 3 abas (`Revisão`, `Transações`, `Limites`) + shell SSR de `/transacoes` sem dados financeiros embutidos | [Screens and IA](#screens-and-ia), [DESIGN.md](./DESIGN.md#components) |
| `E06-FR-02` | Listagem exclusiva de transações Pluggy revisadas (`confirmada` / `ignorada`), `date DESC, id DESC`, exibindo data `dd/mm`, fatura `YYYY-MM`, cartão, descrição, parcela, selo `Projetada`, valor assinado BRL (`Estorno` em verde), categoria e status | [Wireframes mobile-first](#wireframes-mobile-first), [EXPERIENCE.md](./EXPERIENCE.md#component-patterns) |
| `E06-FR-03` | Painel de filtros combináveis (`AND`): busca textual case-insensitive, fatura dinâmica `YYYY-MM` com padrão inteligente BRT/mais recente + `Todas as faturas`, 17 categorias fixas em ordem alfabética, cartão (`Santander AA` / `Itaú Azul`), `Limpar filtros` e paginação `Carregar mais transações` | [Screens and IA](#screens-and-ia), [Interaction map](#interaction-map), [EXPERIENCE.md](./EXPERIENCE.md#key-flows) |
| `E06-FR-04` | Visibilidade padrão de ambos os status revisados (`Todas revisadas`), diferenciação visual clara (`Confirmada` vs. `Ignorada` com valor tachado/atenuado) e segmented control `Todas revisadas` / `Confirmadas` / `Ignoradas` sem expor `pendente` | [Wireframes mobile-first](#wireframes-mobile-first), [DESIGN.md](./DESIGN.md#components) |
| `E06-FR-05` | Troca retroativa inline entre as 17 categorias fixas com confirmação explícita (`Salvar categoria` / `Cancelar`), feedback in-place sem perder filtros/scroll, `suggested_category` somente leitura e fora do caminho principal | [Wireframes mobile-first](#wireframes-mobile-first), [Interaction map](#interaction-map) |
| `E06-FR-06` | Alternância retroativa inline `Ignorar` (`confirmada → ignorada`) e `Restaurar` (`ignorada → confirmada` com categoria válida dentre as 17), mais suporte a `Salvar ignorada`, trava anti-duplo-clique por card e reversão visual em caso de falha | [States and edge cases](#states-and-edge-cases), [EXPERIENCE.md](./EXPERIENCE.md#key-flows) |
| `E06-FR-07` | Microcopy e fluxo deixam claro o efeito imediato no próximo cálculo/relatório (itens `Ignorada` saem do burn-rate, itens `Confirmada` entram com sinal real incluindo estornos), sem adicionar ações redundantes fora de escopo | [EXPERIENCE.md](./EXPERIENCE.md#voice-and-tone) |
| `E06-FR-08` | Reuso integral do padrão `X-API-Key` em `localStorage` (`copiloto_api_key`), tela `.unlock-card` sem dados no SSR, tratamento seguro e rollback visual em `401`/`403`, `404`, `409`, `422`, `500` e falhas de rede | [States and edge cases](#states-and-edge-cases), [EXPERIENCE.md](./EXPERIENCE.md#microcopy-table) |

## Out of scope and deferred

- **Totalizador monetário agregado em `/transacoes` (`E06-OQ-2`):** Explicitamente excluído deste épico. A barra de resultados exibe **apenas contagem de lançamentos** (ex.: `"12 transações"`), nunca soma em `R$`.
- **Visão dupla de fatura nos dias 9 e 10 (`E06-OQ-1` / futuro `E07`):** Explicitamente fora deste corte. O filtro de fatura usa o ciclo padrão em BRT e a seleção individual de uma fatura `YYYY-MM` ou `"Todas as faturas"`, sem introduzir comparador duplo de faturas.
- **Edição de campos estruturais ou exclusão física:** Descrição, valor (`amount_cents`), data, fatura, cartão e parcelas permanecem estritamente somente leitura.
- **Transações `pendente`, registros `source="webhook"` e exportação CSV/gráficos:** Fora de escopo de `/transacoes`.
