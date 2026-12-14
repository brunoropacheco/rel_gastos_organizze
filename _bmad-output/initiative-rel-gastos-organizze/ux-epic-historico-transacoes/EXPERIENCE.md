---
name: "Co-Piloto Financeiro — Consulta e Edição Retroativa de Transações (E06)"
status: final
version: "1.0.0"
sources:
  - ../prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
  - ../ux-epic-migracao-meu-pluggy/EXPERIENCE.md
  - ./DESIGN.md
  - ./ux-epic-historico-transacoes.md
  - ../../../src/app/api/web_shell.py
updated: "2026-12-07"
---

# Experience Spine — Consulta e Edição Retroativa de Transações (E06)

## Foundation

Extensão da experiência mobile-first do Co-Piloto Financeiro (`360px`–`430px` no celular com uma mão; container centralizado `max-width: 680px` no desktop). A navegação superior passa a oferecer **3 abas irmãs** (`Revisão` | `Transações` | `Limites`), separando com clareza o trabalho diário em lote (`/revisao`, apenas `pendente`) da consulta e manutenção retroativa (`/transacoes`, apenas `confirmada` e `ignorada`). O visual é regido pelo delta [DESIGN.md](./DESIGN.md) sobre [ux-epic-migracao-meu-pluggy/DESIGN.md](../ux-epic-migracao-meu-pluggy/DESIGN.md).

## Information Architecture

| Superfície | Acessada a partir de | Propósito | Cobre FRs |
| --- | --- | --- | --- |
| **Barra de Abas Compartilhada (3 colunas)** (`Revisão` \| `Transações` \| `Limites`) | Fixa no topo das 3 telas | Alternância direta em 1 toque entre fila pendente, histórico editável e tetos mensais; mantém o contador de pendentes na aba `Revisão` | `E06-FR-01` |
| **Tela de Desbloqueio (`/transacoes`)** | Primeiro acesso sem chave em `localStorage`, clique em `Trocar chave` ou erro `401`/`403` na leitura | Garantir que nenhum dado financeiro venha no HTML SSR e reaproveitar a mesma `X-API-Key` (`copiloto_api_key`) de `/revisao` e `/limites` | `E06-FR-01`, `E06-FR-08` |
| **Painel de Filtros Combináveis (`AND`)** | Topo de `/transacoes` (quando desbloqueado) | Filtrar por descrição (case-insensitive), fatura (`YYYY-MM` existente no banco ou `Todas as faturas`), cartão (`Santander AA` / `Itaú Azul`), categoria (17 fixas) e status revisado (`Todas revisadas` / `Confirmadas` / `Ignoradas`) | `E06-FR-03`, `E06-FR-04` |
| **Lista de Transações Revisadas + Edição Inline** | Corpo de `/transacoes` | Exibir transações Pluggy revisadas (`date DESC, id DESC`) com paginação `"Carregar mais transações"` e permitir troca de categoria ou alternância `confirmada ↔ ignorada` diretamente no card | `E06-FR-02`, `E06-FR-05`, `E06-FR-06`, `E06-FR-07` |

## Key Flows

### Fluxo 1 — Consulta filtrada de histórico no celular (`E06-UJ-1`)
*Protagonista:* Bruno, no celular, querendo conferir gastos passados de uma fatura ou localizar uma cobrança específica pelo nome/categoria/cartão.

1. Bruno toca na aba **Transações** (`/transacoes`) na barra superior de 3 abas.
2. O HTML SSR chega vazio de transações (`E06-INV-1`). O script verifica `localStorage.getItem('copiloto_api_key')`:
   - **Com chave salva:** dispara `GET /api/transactions` com `X-API-Key`, exibindo 4 cards skeleton enquanto carrega.
   - **Sem chave salva:** exibe `.unlock-card` (*"Informe sua chave de acesso para carregar as transações"*, checkbox `"Lembrar neste aparelho"`, botão `"Carregar transações"`).
3. Ao receber a resposta inicial, a tela popula o `<select>` de **Fatura** com os meses `YYYY-MM` distintos existentes no PostgreSQL (mais `"Todas as faturas"`) e pré-seleciona de forma inteligente o **ciclo atual em BRT** (ou a fatura mais recente com revisadas se o ciclo atual ainda estiver vazio; ou `"Todas as faturas"` se não houver nenhuma transação revisada no banco).
4. O filtro de status abre em **`Todas revisadas`** (exibindo `confirmada` e `ignorada`), a `.results-bar` mostra a contagem (ex.: `"18 transações"`, **sem totalizador monetário**) e os cards aparecem ordenados por `date DESC, id DESC`.
5. Bruno combina qualquer subconjunto de filtros:
   - Digita `"ifood"` na busca → após `300ms` (ou `Enter`), consulta com `q=ifood`.
   - Seleciona `Santander AA` em **Cartão** e `delivery` em **Categoria** → combina todos os filtros em lógica `AND`, reiniciando a paginação para `offset=0`.
   - O link **`Limpar filtros`** aparece à direita na `.results-bar` sempre que qualquer filtro diferir do padrão inicial.
6. **Clímax:** Em segundos, Bruno visualiza os lançamentos exatos com data, fatura `YYYY-MM`, cartão, descrição completa, parcela (`2/6`) + selo `Projetada` (se aplicável), valor assinado em BRL (`-R$` em verde com pill `Estorno` para reembolsos) e badge inequívoco `Confirmada` ou `Ignorada`.

### Fluxo 2 — Alteração retroativa de categoria (`E06-UJ-2` · `E06-FR-05`)
*Protagonista:* Bruno percebe que um supermercado foi classificado em `compras` e quer mover para `alimentacao_casa`.

1. No card localizado em `/transacoes`, Bruno toca no `<select>` de categoria (roda/sheet nativo do celular) e seleciona `alimentacao_casa`.
2. O card ganha borda de atenção (`--warning-text`), exibe pill `Alterada` e revela abaixo do `<select>` os botões **`Salvar categoria`** e **`Cancelar`** — sem encolher o `<select>` e sem abrir modal.
3. Bruno toca em **`Salvar categoria`**. Apenas esse card trava (`disabled`, botão muda para `"Salvando..."`) enquanto envia `PATCH /api/transactions/{id}` com `{ "category_name": "alimentacao_casa" }` e `X-API-Key`.
4. **Clímax (`200 OK`):**
   - O card atualiza in-place (mantendo filtros e posição exata de rolagem), remove o estado *dirty*, exibe o pill verde transitório `Salvo` por 3 segundos e mostra no `#feedback` (`role="alert"`): `"Categoria atualizada para alimentacao_casa."`.
   - Se o filtro de categoria estiver travado em `compras`, o card deixa de casar com o filtro: sai suavemente da lista visível, a contagem decrementa e o banner informa `"Categoria atualizada para alimentacao_casa (oculta pelo filtro atual)."`.
   - O campo `suggested_category` permanece intacto no servidor e o próximo burn-rate/Telegram já considera a nova categoria.

### Fluxo 3 — Ignorar uma transação confirmada (`confirmada → ignorada` · `E06-FR-06`)
*Protagonista:* Bruno decide excluir uma cobrança confirmada (ou um estorno) do cálculo do orçamento.

1. No card com badge `Confirmada`, Bruno toca em **`Ignorar`**.
2. Sem modal desnecessário (já que a ação é 100% reversível), o card trava com `"Salvando..."` e envia `PATCH /api/transactions/{id}` com `{ "review_status": "ignorada" }`.
3. **Clímax (`200 OK`):**
   - Se o filtro de status estiver em `Todas revisadas`: o card permanece no lugar, recebe filete lateral vermelho, badge `Ignorada`, valor tachado em `--ink-secondary` e o botão passa a ser **`Restaurar`**; o banner exibe `"Transação marcada como ignorada. Ela não entra mais no orçamento."`.
   - Se o filtro de status estiver em `Confirmadas`: o card sai da lista filtrada, a contagem decrementa e o banner exibe `"Transação marcada como ignorada (oculta pelo filtro atual)."`.

### Fluxo 4 — Restaurar uma transação ignorada (`ignorada → confirmada` · `E06-FR-06`)
*Protagonista:* Bruno localiza (em `Todas revisadas` ou filtrando por `Ignoradas`) um gasto ou estorno que ignorou por engano.

1. O card `Ignorada` já mostra o `<select>` habilitado e pré-selecionado na categoria persistida (ou na `suggested_category` válida / `outros` se havia sido ignorado sem categoria, acompanhado da micro-pista `Sugestão original: <categoria>`).
2. **Caminho rápido (1 toque):** Se a categoria exibida já estiver certa, Bruno toca direto em **`Restaurar`**. O card trava (`"Salvando..."`) e envia `PATCH /api/transactions/{id}` com `{ "review_status": "confirmada", "category_name": "<categoria selecionada>" }`.
3. **Caminho com troca de categoria:** Se Bruno mudar o `<select>` antes, a barra inline oferece **`Restaurar com esta categoria`** (ação principal → `confirmada`), **`Salvar ignorada`** (mantém `ignorada` com a nova categoria) e **`Cancelar`**.
4. **Clímax (`200 OK`):** O card retorna ao visual ativo com badge `Confirmada`, valor sem tachado (verde se for estorno negativo) e botão **`Ignorar`**; o banner informa `"Transação restaurada em <categoria>. Já conta no orçamento."` (ou `"(oculta pelo filtro atual)"` se o filtro estiver em `Ignoradas`).

### Fluxo 5 — Paginação incremental (`Carregar mais transações`)
1. Quando o recorte possui mais de 50 lançamentos (ex.: `"Todas as faturas"` selecionado), a `.results-bar` exibe `"Mostrando 50 de 134 transações"` e o final da lista mostra o botão **`Carregar mais transações`**.
2. Ao tocar, o botão desabilita com `"Carregando mais..."`, busca o próximo bloco (`offset=50, limit=50`) mantendo todos os filtros ativos e anexa os novos cards sem mover o scroll do usuário.
3. Em caso de falha de rede ao carregar mais, os 50 itens já exibidos permanecem intactos, o botão volta a ficar ativo e o banner informa `"Sem conexão com o servidor. Toque em Carregar mais transações para tentar novamente."`.

## State Patterns

| Estado | Superfície | Tratamento visual e comportamental |
| --- | --- | --- |
| **Bloqueado (`Sem chave`)** | `/transacoes` | Exibe `.unlock-card` sem renderizar filtros nem lista; nenhuma transação vem no HTML SSR (`E06-INV-1`). |
| **Carregando inicial (`K1`)** | `/transacoes` | 4 `.skeleton-card` pulsantes na área de conteúdo enquanto o primeiro `GET /api/transactions` responde. |
| **Carregando pós-filtro** | Lista de `/transacoes` | `.filter-panel` permanece estável (sem perder foco do teclado); `.results-bar` mostra `"Atualizando lista..."` e `.tx-list` exibe skeletons. |
| **Populado padrão (`K0`)** | `/transacoes` | Filtros com fatura padrão BRT/mais recente e status `Todas revisadas`; cards exibindo `Confirmada` e `Ignorada`, parcelas, `Projetada` e `Estorno`; contagem sem totalizador monetário. |
| **Card alterado (*dirty*)** | Card individual | Borda `--warning-text`, pill `Alterada`, `<select>` em largura total + botões inline (`Salvar categoria` / `Cancelar`, ou `Restaurar com esta categoria` / `Salvar ignorada` / `Cancelar`). |
| **Card salvando (`K1 Patch`)** | Card individual | Apenas o card alvo fica `disabled` com rótulo `"Salvando..."`; impede cliques duplicados (`savingIds`). |
| **Sucesso pós-edição (`K2a`)** | Card + `#feedback` | Atualiza card in-place sem resetar filtros nem scroll + pill transitório `Salvo` (3s) + banner verde (`role="alert"`). Se não casar mais com o filtro ativo, remove card da visão e informa no banner. |
| **Erro pós-edição (`K2b`)** | Card + `#feedback` | **Reverte imediatamente** o estado visual do card para o último estado persistido pelo servidor, libera controles do card e exibe banner vermelho específico (`401`/`403`, `404`, `409`, `422`, `500` ou rede). |
| **Lista vazia global** | `/transacoes` | Nenhuma transação revisada existe no PostgreSQL: card `.empty-state` com título `"Nenhuma transação revisada ainda."` e link `.link-btn` `"Ir para Revisão"` (`/revisao`). |
| **Lista vazia pós-filtro** | `/transacoes` | Existem revisadas, mas nenhum item casa com os filtros: mantém `.filter-panel` acessível + card `.empty-state` com botão `"Limpar filtros"`. |
| **Erro na carga inicial / rede** | `/transacoes` | Banner vermelho + botão `"Tentar novamente"` sem quebrar a navegação pelas 3 abas. |

### Storyboard de keyframes — Edição retroativa no celular
`K0 (Fatura atual aberta: 12 transações revisadas)` → `K0b (Bruno filtra por "carrefour" → 2 transações)` → `K0c (Altera select de "compras" para "alimentacao_casa" → borda amarela + "Salvar categoria" / "Cancelar")` → `K1 (Toque em "Salvar categoria" → apenas o card trava em "Salvando...")` → `K2a (200 OK: card atualizado com pill "Salvo" + banner verde, filtros e scroll preservados)` **ou** `K2b (Erro 409/422/500/rede: card reverte para "compras" + banner vermelho claro)`.

## Component Patterns

| Componente | Uso | Regras comportamentais |
| --- | --- | --- |
| **Barra de 3 abas (`.top-nav`)** | Topo de `/revisao`, `/transacoes`, `/limites` | 3 colunas iguais (`1fr 1fr 1fr`), altura `>= 48px`, `aria-current="page"` na aba ativa, badge numérico apenas em `Revisão`. |
| **Busca com limpar (`.search-wrap`)** | Topo do `.filter-panel` | `input[type="search"]`, `font-size: 16px`, debounce `300ms`, `Enter` imediato, botão interno `×` (`aria-label="Limpar busca"`) visível quando há texto. |
| **Select de Fatura (`YYYY-MM`)** | `.filter-panel` | Populado dinamicamente pelas faturas existentes no PostgreSQL em ordem decrescente; formato legível `2026-12 (Dez/2026)` (ou `2026-12 (Ciclo atual)` quando coincidir com o ciclo atual em BRT) + opção `"Todas as faturas"`. |
| **Select de Cartão e Categoria** | `.filter-panel` | Cartão: `"Todos os cartões"`, `"Santander AA"`, `"Itaú Azul"`. Categoria: `"Todas as categorias"` + 17 chaves fixas em ordem alfabética. |
| **Segmented Status (`.segmented-status`)** | Base do `.filter-panel` | 3 botões mutuamente exclusivos (`Todas revisadas`, `Confirmadas`, `Ignoradas`) com `aria-pressed`; nunca expõe `pendente`. |
| **Card de histórico (`.tx-card`)** | Lista de `/transacoes` | Exibe cartão, `dd/mm · Fat. YYYY-MM`, parcela `N/T`, `Projetada` (se `is_projected`), `Estorno` (se `< 0`), status (`Confirmada`/`Ignorada`), valor BRL tabular, descrição e controles inline de edição/status. |

## Voice and Tone

Mantém o português direto, enxuto e sem jargão de API estabelecido em E05.

### Microcopy Table (PT-BR exata)

| Contexto / Elemento | Microcopy exata |
| --- | --- |
| **Abas `.top-nav`** | `Revisão` \| `Transações` \| `Limites` |
| **Título da página (`<title>`)** | `Transações — Co-Piloto Financeiro` |
| **Cabeçalho `<h1>`** | `Transações` |
| **Subtítulo do cabeçalho** | `Consulte lançamentos revisados e corrija categoria ou status quando precisar.` |
| **Ação discreta de chave (desbloqueado)** | `Trocar chave` |
| **Desbloqueio — título / subtítulo** | `Informe sua chave de acesso para carregar as transações` / `Suas transações só são carregadas após validar a chave de acesso.` |
| **Desbloqueio — botão** | `Carregar transações` |
| **Filtro busca — placeholder / aria-label** | `Buscar estabelecimento...` / `Buscar por nome ou descrição` |
| **Filtro Fatura — label / opção todas** | `Fatura` / `Todas as faturas` |
| **Filtro Cartão — label / opções** | `Cartão` / `Todos os cartões`, `Santander AA`, `Itaú Azul` |
| **Filtro Categoria — label / opção todas** | `Categoria` / `Todas as categorias` |
| **Filtro Status — opções** | `Todas revisadas` \| `Confirmadas` \| `Ignoradas` |
| **Barra de resultados — contagem** | `1 transação` / `N transações` / `Mostrando X de Y transações` / `Atualizando lista...` |
| **Ação limpar filtros** | `Limpar filtros` |
| **Badges do card** | `Confirmada` \| `Ignorada` \| `Projetada` \| `Estorno` \| `Alterada` \| `Salvo` |
| **Micro-pista (somente fallback em ignorada)** | `Sugestão original: <categoria>` |
| **Botões inline — card `Confirmada`** | `Ignorar` · (quando dirty) `Salvar categoria` \| `Cancelar` |
| **Botões inline — card `Ignorada`** | `Restaurar` · (quando dirty) `Restaurar com esta categoria` \| `Salvar ignorada` \| `Cancelar` |
| **Estado de carregamento no card** | `Salvando...` |
| **Paginação — botão / carregando** | `Carregar mais transações` / `Carregando mais...` |
| **Vazio global — título / subtítulo / CTA** | `Nenhuma transação revisada ainda.` / `Confirme ou ignore lançamentos na aba Revisão para vê-los neste histórico.` / `Ir para Revisão` |
| **Vazio pós-filtro — título / subtítulo / CTA** | `Nenhuma transação encontrada.` / `Tente ajustar ou limpar os filtros aplicados acima.` / `Limpar filtros` |
| **Sucesso — categoria atualizada** | `Categoria atualizada para <categoria>.` *(sufixo ` (oculta pelo filtro atual).` se sair do filtro)* |
| **Sucesso — movida para ignorada** | `Transação marcada como ignorada. Ela não entra mais no orçamento.` *(ou `Transação marcada como ignorada (oculta pelo filtro atual).`)* |
| **Sucesso — restaurada para confirmada** | `Transação restaurada em <categoria>. Já conta no orçamento.` *(ou `Transação restaurada em <categoria> (oculta pelo filtro atual).`)* |
| **Sucesso — categoria atualizada em ignorada** | `Categoria da transação ignorada atualizada para <categoria>.` |
| **Erro `401` / `403`** | `Chave de acesso inválida. Verifique e tente novamente.` |
| **Erro `404`** | `Transação não encontrada. Recarregue a lista para ver os dados atualizados.` |
| **Erro `409` (item ainda pendente)** | `Esta transação ainda está pendente. Revise-a na aba Revisão.` |
| **Erro `422` (payload ou filtro inválido)** | `Dados inválidos para esta operação. Verifique a categoria selecionada e tente novamente.` |
| **Erro `500` (falha interna/banco)** | `Não foi possível salvar a alteração agora. O estado anterior foi mantido — tente novamente.` |
| **Erro de rede / timeout na edição** | `Sem conexão com o servidor. O estado anterior foi mantido — tente novamente.` |
| **Erro de rede / servidor na leitura** | `Não foi possível carregar as transações. Tente novamente.` (com botão `Tentar novamente`) |

| Fazer | Evitar |
| --- | --- |
| `"12 transações"` | `"12 transações · Total: R$ 2.430,00"` (totalizador fora de escopo `E06-OQ-2`) |
| `"Restaurar"` / `"Ignorar"` | `"Mudar review_status para confirmada"` / `"Soft-delete"` |
| `"Esta transação ainda está pendente. Revise-a na aba Revisão."` | `"HTTP 409 Conflict — status pending not editable"` |
| `"Nenhuma transação encontrada."` | `"Array vazio retornado por GET /api/transactions"` |

## Accessibility Floor

- **Alvos de toque:** `>= 48px` nas 3 abas superiores; `>= 44px` em todos os campos de filtro, chips de status, selects de categoria e botões inline.
- **Anti-zoom iOS:** `font-size: 16px` obrigatório em `input[type="search"]`, `input[type="password"]` e em todos os `<select>`.
- **Foco e teclado:** anel de foco visível (`border-color: var(--accent-primary)` + `box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.25)`) em ordem natural de cima para baixo (`top-nav` → `filter-panel` → `results-bar` → `tx-list` → `btn-load-more`).
- **Anúncios acessíveis:** `#feedback` com `role="alert"` para toda confirmação/erro de mutação; `.results-bar` com `aria-live="polite"` para atualização da contagem de resultados após filtros.
- **Zero vazamento de segredos:** a chave de acesso usa `type="password"`, nunca aparece em query strings, mensagens de erro ou logs do navegador.
