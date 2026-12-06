---
name: "Co-Piloto Financeiro — Tema Dark Slate (E05)"
description: "Tema escuro funcional mobile-first herdado de /limites, refinado para leitura noturna rápida e toque confortável nas telas de Revisão de Categorias e Limites Mensais."
colors:
  bg-canvas: '#0F172A'
  surface-card: '#1E293B'
  surface-inset: '#141E33'
  surface-muted: '#172033'
  border-default: '#334155'
  border-subtle: '#263245'
  ink-primary: '#F8FAFC'
  ink-secondary: '#94A3B8'
  ink-on-accent: '#0F172A'
  accent-primary: '#38BDF8'
  accent-hover: '#0284C7'
  accent-tint: '#132B3E'
  success-text: '#4ADE80'
  success-bg: '#112B25'
  warning-text: '#FBBF24'
  warning-bg: '#2A2315'
  danger-text: '#F87171'
  danger-bg: '#2D1821'
  card-santander-bg: '#2D1720'
  card-santander-text: '#FCA5A5'
  card-itau-bg: '#14243D'
  card-itau-text: '#7DD3FC'
typography:
  page-title:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '1.3rem'
    fontWeight: '700'
    lineHeight: '1.25'
  card-title:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '0.96rem'
    fontWeight: '600'
    lineHeight: '1.35'
  body:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '0.94rem'
    fontWeight: '400'
    lineHeight: '1.45'
  amount:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '1.05rem'
    fontWeight: '700'
    lineHeight: '1.2'
  meta:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    fontSize: '0.8rem'
    fontWeight: '500'
    lineHeight: '1.3'
rounded:
  sm: '6px'
  md: '10px'
  lg: '14px'
  full: '9999px'
spacing:
  '1': '4px'
  '2': '8px'
  '3': '12px'
  '4': '16px'
  '5': '20px'
  '6': '24px'
components:
  nav-bar:
    background: '{colors.surface-card}'
    border: '{colors.border-default}'
    activeBackground: '{colors.accent-tint}'
    activeText: '{colors.accent-primary}'
    inactiveText: '{colors.ink-secondary}'
    minHeight: '48px'
  transaction-card:
    background: '{colors.surface-inset}'
    border: '{colors.border-default}'
    radius: '{rounded.md}'
    padding: '{spacing.3}'
  category-select:
    background: '{colors.bg-canvas}'
    border: '{colors.border-default}'
    focusBorder: '{colors.accent-primary}'
    text: '{colors.ink-primary}'
    radius: '{rounded.sm}'
    minHeight: '44px'
  button-primary:
    background: '{colors.accent-primary}'
    hoverBackground: '{colors.accent-hover}'
    text: '{colors.ink-on-accent}'
    radius: '{rounded.md}'
    minHeight: '48px'
  button-report:
    background: 'transparent'
    hoverBackground: '{colors.accent-tint}'
    border: '{colors.accent-primary}'
    text: '{colors.accent-primary}'
    radius: '{rounded.md}'
    minHeight: '44px'
  button-ignore:
    background: '{colors.surface-muted}'
    border: '{colors.border-default}'
    text: '{colors.ink-secondary}'
    activeBackground: '{colors.danger-bg}'
    activeBorder: '{colors.danger-text}'
    activeText: '{colors.danger-text}'
    radius: '{rounded.sm}'
    minHeight: '44px'
  total-summary-box:
    background: '{colors.accent-tint}'
    border: '{colors.accent-primary}'
    valueColor: '{colors.accent-primary}'
    radius: '{rounded.md}'
    padding: '{spacing.4}'
---

## Brand & Style

Interface pessoal, utilitária e direta, pensada para o Bruno revisar os gastos do dia no celular em menos de dois minutos à noite e ajustar limites mensais sem distração. Evolui diretamente o tema escuro slate já validado em `/limites`, removendo referências ao "Organizze", elevando o conforto de toque em telas pequenas e destacando imediatamente o que exige atenção (estornos em verde, valores alinhados em dígitos tabulares e ações em lote claras).

## Colors

- **Canvas (`{colors.bg-canvas}`) e Card (`{colors.surface-card}`):** base escura de baixo cansaço visual para uso noturno no celular. Cards de transação e linhas de categoria usam `{colors.surface-inset}` para criar separação limpa sem depender de sombras pesadas.
- **Destaque único (`{colors.accent-primary}` / `{colors.accent-hover}`):** reservado exclusivamente para a aba ativa, foco de inputs, soma total mensal, botão primário de salvar em lote e contorno/texto do botão secundário de disparo sob demanda do relatório no Telegram (`button-report`, com hover em `{colors.accent-tint}`).
- **Sinais semânticos:**
  - `{colors.success-text}` sobre `{colors.success-bg}` para feedback de salvamento **e** para destacar **estornos/reembolsos** (`-R$`), sinalizando visualmente que abatem o gasto.
  - `{colors.warning-text}` sobre `{colors.warning-bg}` para o indicador discreto de categoria alterada manualmente antes do envio em lote.
  - `{colors.danger-text}` sobre `{colors.danger-bg}` para erros de validação/autenticação e para marcar cards colocados em modo `Ignorar`.
- **Identificação rápida dos cartões:** pills discretos diferenciando **Santander AA** (`{colors.card-santander-text}` / `{colors.card-santander-bg}`) e **Itaú Azul** (`{colors.card-itau-text}` / `{colors.card-itau-bg}`) sem poluir o card.

## Typography

Fonte nativa do sistema (`system-ui` / San Francisco no iOS / Roboto no Android) para carregamento instantâneo sem fontes externas.

- Todos os valores monetários (`{typography.amount}`), parcelas e soma total usam `font-variant-numeric: tabular-nums` para leitura vertical imediata.
- Nomes de categoria mantêm exatamente os 17 identificadores atuais do Bruno (`alimentacao_casa`, `transp(ub+gas+vel+ccr)`, etc.) sem truncar com reticências.

## Layout & Spacing

Escala base de 4px (`{spacing.1}` a `{spacing.6}`). Coluna única mobile-first (`100%` com padding lateral de `{spacing.4}` no celular; container centralizado com `max-width: 680px` no desktop).

- **Barra de abas fixa no topo** (`Revisão` | `Limites`) para alternância em 1 toque sem sobrepor gestos nativos do iOS/Android.
- **Rodapé fixo (sticky bar)** na base da tela exibindo resumo dinâmico e o botão primário de salvamento em lote (`Salvar tudo` na Revisão; `Salvar limites` em Limites) com `padding-bottom` respeitando `env(safe-area-inset-bottom)`.

## Elevation & Depth

Separação tonal por camadas (`{colors.bg-canvas}` → `{colors.surface-card}` → `{colors.surface-inset}`) com bordas de `1px` em `{colors.border-default}`. Somente o rodapé fixo de salvamento usa leve elevação para se destacar sobre a lista em rolagem.

## Shapes

- `{rounded.sm}` (`6px`) em inputs, selects e botão secundário `Ignorar`.
- `{rounded.md}` (`10px`) em cards de transação, linhas de categoria, caixa de total, botão primário (`button-primary`) e botão secundário de relatório (`button-report`).
- `{rounded.lg}` (`14px`) no container principal em desktop.
- `{rounded.full}` (`9999px`) apenas em pills compactos de cartão (`Santander AA`, `Itaú Azul`), parcela (`2/6`) e badge `Estorno`.

## Components

- **Barra de navegação (`nav-bar`):** duas abas iguais (50% / 50%), altura mínima `48px`, exibindo contador discreto de pendentes na aba `Revisão` quando > 0.
- **Botão secundário de relatório (`button-report`):** botão outline de largura total (`width: 100%`, `min-height: 44px`, margem inferior `{spacing.3}`) exibido em `/revisao` logo acima da área de feedback e conteúdo para disparar `POST /api/reports/telegram` sob demanda. Usa fundo `transparent`, borda `1px` e texto em `{colors.accent-primary}`, raio `{rounded.md}`, hover em `{colors.accent-tint}` e estado desabilitado (`opacity: 0.6`, rótulo `"Enviando relatório..."`) durante o envio.
- **Card de transação (`transaction-card`):** 3 faixas verticais limpas — (1) meta superior (pill do cartão + data + pill de parcela opcional à esquerda; valor BRL tabular à direita), (2) descrição completa do estabelecimento sem corte, (3) controle de ação (select de 17 categorias ocupando o espaço principal + botão toggle `Ignorar` ao lado, ambos com `>= 44px` de altura). Quando marcado como `Ignorar`, o card reduz opacidade para `0.55`, risca o valor/descrição e alterna o botão para `Desfazer`.
- **Linha de limite (`category-row`):** nome exato da categoria à esquerda (quebrando linha suavemente se necessário no celular estreito) e input numérico com prefixo `R$` à direita (`min-height: 44px`, `inputmode="decimal"` para abrir teclado numérico no celular).
- **Rodapé fixo de salvamento (`sticky-action-bar`):** mostra resumo em tempo real (`5 confirmar · 1 ignorar` ou `Total: R$ 17.500,00`) + botão primário `button-primary` de largura total no celular.

## Do's and Don'ts

| Fazer | Evitar |
| --- | --- |
| Destacar estornos (`-R$`) com cor verde + badge `Estorno` | Mostrar estorno na mesma cor de compra comum |
| Garantir alvos de toque `>= 44px` em selects, inputs e botões | Inputs ou botões apertados que exigem zoom no iOS (`font-size < 16px` em inputs causa zoom automático no Safari iOS!) |
| Usar `font-size: 16px` nos inputs/selects no mobile | `font-size: 14px` em `<select>`/`<input>` no Safari mobile |
| Manter os 17 nomes exatos de categoria do Bruno | Renomear ou abreviar as categorias sem pedido |
| Zero requisições externas (CSS/JS inline) | Importar CDNs de fontes ou bibliotecas de ícones |
