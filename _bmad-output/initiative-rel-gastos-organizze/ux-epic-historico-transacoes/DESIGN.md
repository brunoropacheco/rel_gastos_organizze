---
name: "Co-Piloto Financeiro — Delta Visual Histórico de Transações (E06)"
description: "Extensão do tema Dark Slate de E05 para navegação em 3 abas, painel de filtros combináveis, diferenciação de status revisados (Confirmada/Ignorada) e edição retroativa inline em /transacoes."
extends: "../ux-epic-migracao-meu-pluggy/DESIGN.md"
colors:
  projected-bg: '#132B3E'
  projected-text: '#7DD3FC'
  projected-border: '#1E4A6B'
  status-confirmed-bg: '#112B25'
  status-confirmed-text: '#4ADE80'
  status-confirmed-border: '#1F5143'
  status-ignored-bg: '#2D1821'
  status-ignored-text: '#F87171'
  status-ignored-border: '#5A2A3B'
  segmented-track: '#0F172A'
  segmented-active-bg: '#132B3E'
typography:
  tab-label-compact:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '0.86rem'
    fontWeight: '600'
    lineHeight: '1.2'
  filter-label:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '0.76rem'
    fontWeight: '600'
    lineHeight: '1.2'
  hint-subtle:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '0.75rem'
    fontWeight: '400'
    lineHeight: '1.3'
components:
  nav-bar-3col:
    columns: '1fr 1fr 1fr'
    background: '{inherited.colors.surface-card}'
    border: '{inherited.colors.border-default}'
    activeBackground: '{inherited.colors.accent-tint}'
    activeText: '{inherited.colors.accent-primary}'
    inactiveText: '{inherited.colors.ink-secondary}'
    minHeight: '48px'
    paddingX: '6px'
    gap: '5px'
  filter-panel:
    background: '{inherited.colors.surface-card}'
    border: '{inherited.colors.border-default}'
    radius: '{inherited.rounded.md}'
    padding: '{inherited.spacing.3}'
    gap: '{inherited.spacing.2}'
  search-input:
    background: '{inherited.colors.bg-canvas}'
    border: '{inherited.colors.border-default}'
    focusBorder: '{inherited.colors.accent-primary}'
    text: '{inherited.colors.ink-primary}'
    placeholder: '{inherited.colors.ink-secondary}'
    radius: '{inherited.rounded.sm}'
    minHeight: '44px'
    fontSize: '16px'
  segmented-status:
    trackBackground: '{colors.segmented-track}'
    border: '{inherited.colors.border-default}'
    activeBackground: '{colors.segmented-active-bg}'
    activeBorder: '{inherited.colors.accent-primary}'
    activeText: '{inherited.colors.accent-primary}'
    inactiveText: '{inherited.colors.ink-secondary}'
    radius: '{inherited.rounded.sm}'
    minHeight: '44px'
  pill-projected:
    background: '{colors.projected-bg}'
    border: '{colors.projected-border}'
    text: '{colors.projected-text}'
    radius: '{inherited.rounded.full}'
  pill-status-confirmed:
    background: '{colors.status-confirmed-bg}'
    border: '{colors.status-confirmed-border}'
    text: '{colors.status-confirmed-text}'
    radius: '{inherited.rounded.full}'
  pill-status-ignored:
    background: '{colors.status-ignored-bg}'
    border: '{colors.status-ignored-border}'
    text: '{colors.status-ignored-text}'
    radius: '{inherited.rounded.full}'
  transaction-card-history:
    background: '{inherited.colors.surface-inset}'
    border: '{inherited.colors.border-default}'
    dirtyBorder: '{inherited.colors.warning-text}'
    ignoredBorder: '{colors.status-ignored-border}'
    ignoredAccentRail: '{inherited.colors.danger-text}'
    radius: '{inherited.rounded.md}'
    padding: '{inherited.spacing.3}'
  button-save-inline:
    background: '{inherited.colors.accent-primary}'
    hoverBackground: '{inherited.colors.accent-hover}'
    text: '{inherited.colors.ink-on-accent}'
    radius: '{inherited.rounded.sm}'
    minHeight: '44px'
  button-restore:
    background: '{colors.status-confirmed-bg}'
    border: '{colors.status-confirmed-border}'
    hoverBorder: '{inherited.colors.success-text}'
    text: '{inherited.colors.success-text}'
    radius: '{inherited.rounded.sm}'
    minHeight: '44px'
  button-load-more:
    background: '{inherited.colors.surface-card}'
    hoverBackground: '{inherited.colors.accent-tint}'
    border: '{inherited.colors.border-default}'
    text: '{inherited.colors.accent-primary}'
    radius: '{inherited.rounded.md}'
    minHeight: '44px'
---

## Brand & Style

Este documento é um **delta aditivo** sobre [ux-epic-migracao-meu-pluggy/DESIGN.md](../ux-epic-migracao-meu-pluggy/DESIGN.md). Toda a paleta base Dark Slate (`#0F172A` / `#1E293B` / `#141E33` / `#38BDF8`), tipografia nativa do sistema, escala de espaçamento de `4px`, raios e padrões de botão/card de E05 permanecem a fonte da verdade.

A tela `/transacoes` herda a mesma estética utilitária e noturna de `/revisao` e `/limites`, acrescentando densidade controlada para consulta rápida no celular: filtros agrupados em um único bloco limpo no topo, leitura imediata do que entra vs. sai do orçamento (`Confirmada` vs. `Ignorada`) e edição inline sem modais nem rodapé fixo.

## Colors

Sem criar uma segunda paleta — os novos tokens apenas dão bordas sutis às cores semânticas já existentes em E05:

- **Status `Confirmada` (`{colors.status-confirmed-text}` sobre `{colors.status-confirmed-bg}` com borda `{colors.status-confirmed-border}`):** sinaliza de relance que a transação compõe o burn-rate. A borda discreta diferencia o pill de status do pill `Estorno` (que não usa borda, ficando limpo ao lado do valor negativo).
- **Status `Ignorada` (`{colors.status-ignored-text}` sobre `{colors.status-ignored-bg}` com borda `{colors.status-ignored-border}`):** sinaliza que a transação está fora do burn-rate. No card ignorado, um filete lateral esquerdo de `3px` em `{inherited.colors.danger-text}` substitui a borda inteira vermelha forte usada em `/revisao`, tornando listas com múltiplos itens ignorados menos cansativas de ler à noite.
- **Parcela projetada (`{colors.projected-text}` sobre `{colors.projected-bg}` com borda `{colors.projected-border}`):** identifica parcelas `N/T` projetadas do Santander AA (`is_projected == true`) sem competir com as cores de alerta (`warning`/`danger`).
- **Controle segmentado (`{colors.segmented-track}` / `{colors.segmented-active-bg}`):** encaixa o seletor de status dentro do painel de filtros com contraste limpo entre a opção ativa (`--accent-primary`) e as inativas (`--ink-secondary`).

## Typography

Herda a pilha nativa (`system-ui`) e os papéis tipográficos de E05, com três ajustes pontuais:

- **`{typography.tab-label-compact}` (`0.86rem`, `600`):** aplicado às abas `.nav-tab` em viewports `< 420px` (subindo para `0.94rem` em `>= 420px`) para acomodar 3 abas (`Revisão`, `Transações`, `Limites`) sem quebra nem truncamento em `360px`.
- **`{typography.filter-label}` (`0.76rem`, `600`, `--ink-secondary`):** rótulos compactos acima dos `<select>` de `Fatura`, `Cartão` e `Categoria` no painel de filtros.
- **`{typography.hint-subtle}` (`0.75rem`, `400`, `--ink-secondary`):** usado apenas na micro-pista somente leitura `Sugestão original: <categoria>` quando um item ignorado sem categoria salva recebe fallback, e na data de fatura `Fat. YYYY-MM`.
- **Regra imutável:** `font-size: 16px` obrigatório em todos os `<input>` e `<select>` no mobile para evitar zoom automático no Safari iOS; `font-variant-numeric: tabular-nums` em valores BRL, datas, faturas, parcelas e contadores.

## Layout & Spacing

Herda a coluna única mobile-first (`100%` com `padding: 16px`; `max-width: 680px` centralizado no desktop) e o ritmo de `4px`:

- **Navegação superior (`.top-nav`):** `display: grid; grid-template-columns: 1fr 1fr 1fr;`. Em `360px`, cada coluna recebe `120px`; com `padding: 0 6px` e `gap: 5px`, o badge `#pending-badge` (`padding: 1px 6px`, `font-size: 0.72rem`) cabe confortavelmente ao lado de `Revisão`.
- **Grid interno do `.filter-panel`:**
  1. Linha 1 (100%): campo de busca `input[type="search"]`.
  2. Linha 2 (`grid-template-columns: 1fr 1fr; gap: 8px`): `Fatura` à esquerda e `Cartão` à direita.
  3. Linha 3 (100%): `Categoria` (100% de largura para evitar corte em `transp(ub+gas+vel+ccr)`).
  4. Linha 4 (`grid-template-columns: 1.25fr 1fr 0.9fr; gap: 4px`): controle segmentado de status (`Todas revisadas` \| `Confirmadas` \| `Ignoradas`) cabendo em linha única desde `360px`.
- **Barra de resultados (`.results-bar`):** `display: flex; align-items: center; justify-content: space-between; min-height: 36px; margin: 12px 0 10px;` — contador numérico à esquerda, `"Limpar filtros"` à direita. **Nunca incluir caixa `.total-box` ou soma monetária em `/transacoes`.**
- **Sem `.sticky-footer`:** O `<main class="screen-body">` mantém `padding-bottom: calc(28px + env(safe-area-inset-bottom, 0px))` para conforto de rolagem até o botão `"Carregar mais transações"`.

## Elevation & Depth

Mantém a separação puramente tonal de E05, sem sombras novas:
- Camada 0: `--bg-canvas` (`#0F172A`) — fundo da página e interior dos inputs/selects.
- Camada 1: `--surface-card` (`#1E293B`) — `.top-nav`, `.filter-panel` e `.btn-load-more`.
- Camada 2: `--surface-inset` (`#141E33`) — `.tx-card`, `.unlock-card` e `.empty-state`.

## Shapes

Herda integralmente `{rounded.sm}` (`6px`), `{rounded.md}` (`10px`), `{rounded.lg}` (`14px`) e `{rounded.full}` (`9999px`):
- Inputs, `<select>`, segmented control e botões inline de card (`Salvar categoria`, `Cancelar`, `Ignorar`, `Restaurar`): `{inherited.rounded.sm}` (`6px`).
- `.filter-panel`, `.tx-card` e `.btn-load-more`: `{inherited.rounded.md}` (`10px`).
- Todos os pills (`Santander AA`, `Itaú Azul`, `2/6`, `Projetada`, `Estorno`, `Confirmada`, `Ignorada`, `Alterada`, `Salvo`): `{inherited.rounded.full}` (`9999px`).

## Components

### 1. Barra de navegação de 3 abas (`nav-bar-3col`)
- Evolui `.top-nav` em `SHARED_STYLES` de `1fr 1fr` para `1fr 1fr 1fr`.
- `min-height: 48px`; texto `white-space: nowrap`; `border-bottom: 2px solid transparent` (ativo: `--accent-primary`, fundo `--accent-tint`).
- Somente a aba `Revisão` carrega `#pending-badge` (em `/transacoes` e `/limites`, permanece `hidden` por padrão salvo se populado pelo shell).

### 2. Painel de filtros (`filter-panel`) + Busca (`search-input`) + Status (`segmented-status`)
- Container único `.filter-panel` com fundo `--surface-card`, borda `1px solid var(--border-default)`, `padding: 12px`, `border-radius: 10px`, `margin-bottom: 12px`.
- **Campo de busca (`.search-wrap`):** wrapper `position: relative` com `input[type="search"]` (`padding: 8px 40px 8px 12px`, `min-height: 44px`, `font-size: 16px`) e botão limpar `.btn-clear-search` (`×`, `width: 36px; height: 36px`, posicionado à direita, exibido apenas quando o input tem conteúdo).
- **Segmented control de status (`.segmented-status`):** trilha em `{colors.segmented-track}` com borda `--border-default`, `padding: 3px`, contendo 3 `<button type="button">` com `min-height: 38px` (altura total do componente `>= 44px`), `font-size: 0.78rem` em `< 400px` e `0.83rem` em `>= 400px`, `font-weight: 600`. Opção ativa usa `aria-pressed="true"`, fundo `{colors.segmented-active-bg}`, borda `1px solid var(--accent-primary)` e texto `--accent-primary`.

### 3. Card de transação no histórico (`transaction-card-history`)
Reutiliza a estrutura de 3 faixas de `.tx-card` de E05 com adaptações para histórico + edição inline:
- **Faixa 1 (`.tx-meta-row`):**
  - Esquerda (`.tx-pills`): pill do cartão (`Santander AA` / `Itaú Azul`), data + fatura (`06/12 · Fat. 2026-12` em `.tx-date`), pill de parcela opcional (`2/6`), pill `Projetada` opcional (`pill-projected`), pill `Estorno` opcional (`pill-refund`), pill de status obrigatório (`pill-status-confirmed` ou `pill-status-ignored`) e pill transitório `Alterada` (`pill-modified`) ou `Salvo` (`pill-refund`, 3s).
  - Direita: `.tx-amount` em `tabular-nums`. Compras em `--ink-primary`, estornos em `--success-text`.
- **Faixa 2 (`.tx-desc`):** descrição completa sem truncamento (`word-break: break-word`). Se houver pista de fallback de sugestão (apenas em item `ignorada` sem categoria salva), renderiza `<div class="tx-hint">` em `{typography.hint-subtle}` logo abaixo.
- **Faixa 3 (`.tx-controls` + `.tx-dirty-actions`):**
  - Em repouso (não modificado):
    - Card `confirmada`: `<select class="cat-select">` (`flex: 1`) + `<button class="btn-ignore">Ignorar</button>` (`min-width: 86px`).
    - Card `ignorada`: `<select class="cat-select">` (`flex: 1`, **sempre habilitado** para escolher categoria antes de restaurar) + `<button class="btn-restore">Restaurar</button>` (`min-width: 92px`).
  - Em estado *dirty* (categoria alterada localmente antes de salvar):
    - Card recebe classe `.modified` (`border-color: var(--warning-text)`).
    - `<select>` ocupa 100% da linha para manter legibilidade de categorias longas; o botão `Ignorar`/`Restaurar` da linha superior cede lugar à barra `.tx-dirty-actions` (`display: flex; gap: 8px; flex-wrap: wrap`):
      - Se `confirmada`: **`Salvar categoria`** (`.btn-save-inline`, `flex: 1`) + **`Cancelar`** (`.btn-ignore`, `min-width: 92px`).
      - Se `ignorada`: **`Restaurar com esta categoria`** (`.btn-restore`, `flex: 1`) + **`Salvar ignorada`** (`.btn-ignore`) + **`Cancelar`** (`.btn-ignore`).
- **Tratamento visual de `.tx-card.status-ignored`:**
  - `border-color: var(--status-ignored-border)` e `border-left: 3px solid var(--danger-text)`.
  - `.tx-amount`: `color: var(--ink-secondary); text-decoration: line-through;` (fica imediato que o valor não entra no burn-rate, mesmo em estorno ignorado).
  - `.tx-desc`: `opacity: 0.82` (sem riscar a descrição inteira, preservando leitura confortável de estabelecimentos longos no histórico).
  - `.tx-controls` / `.tx-dirty-actions`: `opacity: 1` (ação `Restaurar` sempre nítida).
- **Estado `Salvando...` por card (`.tx-card.is-saving`):**
  - Controles do próprio card desabilitados (`disabled`, `opacity: 0.65`, `cursor: wait`), rótulo do botão acionado alterado para `"Salvando..."`. Demais cards da lista permanecem livres para leitura.

### 4. Botão de paginação (`button-load-more`)
- Largura `100%`, `min-height: 44px`, `margin-top: 12px`, fundo `--surface-card`, borda `1px solid var(--border-default)`, texto `--accent-primary`, hover `--accent-tint`, estado `disabled` com `opacity: 0.6` e texto `"Carregando mais..."`.

## Do's and Don'ts

| Fazer | Evitar |
| --- | --- |
| Manter a barra de resultados exibindo apenas contagem (`"12 transações"`) | Inserir soma monetária agregada em `R$` na tela `/transacoes` (`E06-OQ-2`) |
| Usar `opacity: 1` nos botões/selects de cards `Ignorada` e tachar apenas o valor | Aplicar `opacity: 0.55` no card inteiro dificultando tocar em `Restaurar` |
| Expandir ações `Salvar categoria` / `Cancelar` abaixo do `<select>` quando dirty | Espremer `<select>` + `Salvar` + `Ignorar` na mesma linha de `360px` |
| Manter `font-size: 16px` nos inputs de busca e selects de filtro/card | Usar `14px` em inputs de filtro causando auto-zoom no Safari iOS |
| Exibir `suggested_category` apenas quando houver fallback em item ignorado | Poluir todo card com duas linhas de categoria (atual + sugerida) |
| Tratar `360px`–`430px` com 3 abas em linha única sem scroll horizontal | Deixar `"Transações"` quebrar em duas linhas ou estourar a largura da aba |
