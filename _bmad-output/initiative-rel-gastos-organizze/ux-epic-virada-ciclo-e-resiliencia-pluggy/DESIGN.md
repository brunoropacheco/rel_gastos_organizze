---
name: "Co-Piloto Financeiro — Delta Visual Virada de Ciclo e Resiliência Pluggy (E07)"
description: "Delta mínimo aditivo sobre o tema Dark Slate de E05/E06 adicionando competência de fatura (dd/mm · Fat. YYYY-MM) e pill sutil Próx. fatura nos cards pendentes de /revisao, além da gramática visual da mensagem empilhada no Telegram nos dias 9–10."
extends: "../ux-epic-historico-transacoes/DESIGN.md"
colors: {}
typography: {}
components:
  pill-next-invoice:
    background: '{inherited.colors.projected-bg}'
    border: '{inherited.colors.projected-border}'
    text: '{inherited.colors.projected-text}'
    radius: '{inherited.rounded.full}'
    fontSize: '0.72rem'
    fontWeight: '600'
    padding: '2px 8px'
  review-card-date-meta:
    color: '{inherited.colors.ink-secondary}'
    fontSize: '0.78rem'
    fontWeight: '400'
    fontVariantNumeric: 'tabular-nums'
    format: 'dd/mm · Fat. YYYY-MM'
---

## Brand & Style

Este documento é um **delta mínimo aditivo** sobre [ux-epic-historico-transacoes/DESIGN.md](../ux-epic-historico-transacoes/DESIGN.md) e [ux-epic-migracao-meu-pluggy/DESIGN.md](../ux-epic-migracao-meu-pluggy/DESIGN.md). **Nenhuma cor nova, nenhuma fonte nova e nenhum novo padrão de layout são introduzidos na aplicação web.**

O objetivo visual do E07 é cirúrgico em duas superfícies:
1. **Cards pendentes de `/revisao`:** alinhar o metadado de data ao mesmo formato já consolidado em `/transacoes` (`dd/mm · Fat. YYYY-MM`) e destacar com o pill discreto **`Próx. fatura`** — reaproveitando exatamente os tokens já existentes `--projected-bg`, `--projected-text` e `--projected-border` em `SHARED_STYLES` (`src/app/api/web_shell.py`) — quando o item pertencer a uma competência futura em relação ao ciclo atual em BRT.
2. **Mensagem consolidada do Telegram nos dias 9 e 10 (e bloco de alerta Open Finance):** aplicar uma gramática tipográfica e hierárquica limpa em texto simples/Markdown do Telegram, otimizada para leitura vertical de 10 segundos no celular sem exceder o orçamento da URL GET do CallMeBot (`<= 3.500` caracteres URL-encoded).

## Colors

Zero novos tokens de cor. O selo **`Próx. fatura`** reutiliza deliberadamente a tríade azul-gelo já definida em `SHARED_STYLES` para projeções/futuro (`--projected-*`), mantendo coerência semântica ("item pertencente à próxima fatura / ciclo futuro") sem competir com as cores de ação ou erro:

- **`.pill-next-invoice` (`Próx. fatura`):**
  - Fundo: `var(--projected-bg)` (`#132B3E`)
  - Texto: `var(--projected-text)` (`#7DD3FC`)
  - Borda: `1px solid var(--projected-border)` (`#1E4A6B`)
  - Contraste verificado: `#7DD3FC` sobre `#132B3E` = **`~9.1:1`** (WCAG AAA para texto normal e pills pequenos).
- **Por que não usar `--warning-*` ou `--danger-*`?** Entrar na próxima fatura a partir do dia 9 é um comportamento **normal e esperado** do ciclo — não um erro nem uma alteração manual. Reservar `--warning-*` para `Alterada` e `--danger-*` para `Ignorar` evita ruído visual nos dias 9 e 10 quando metade da fila pertence à próxima fatura.
- **Compatibilidade com `.pill-itau`:** embora ambos pertençam à família azul, `.pill-itau` (`#14243D` sem borda) fica sempre na primeira posição à esquerda, enquanto `.pill-next-invoice` traz borda de `1px` em `--projected-border` (`#1E4A6B`) e aparece **após** `.tx-date`, garantindo separação visual imediata mesmo em cards do Itaú Azul.

## Typography

Herda integralmente a pilha nativa do sistema (`system-ui`) e os papéis tipográficos de E05/E06:

- **`.tx-date` em `/revisao`:** mantém `font-size: 0.78rem`, `color: var(--ink-secondary)`, `font-variant-numeric: tabular-nums`. Passa a exibir `dd/mm · Fat. YYYY-MM` (idêntico a `/transacoes`) usando o ponto médio `·` com espaços simples.
- **`.pill-next-invoice`:** herda `.pill` (`font-size: 0.72rem`, `font-weight: 600`, `line-height: 1.3`, `padding: 2px 8px`, `border-radius: var(--rounded-full)`, `white-space: nowrap`).
- **Hierarquia tipográfica no Telegram (Markdown nativo):**
  - Título de abertura: `*Virada de Ciclo — DD/MM*` (negrito, 1 linha).
  - Cabeçalho de bloco: emoji âncora (`🔒` fechando / `🚀` em andamento) + `*Nome do Bloco — Mês/Ano*` + qualificador temporal entre parênteses (`(fecha em 1d)`, `(fecha hoje)`, `(em andamento)`).
  - Barras de progresso de bloco: mantidas em **10 blocos Unicode** (`[████████░░] 83%`) apenas no topo de cada um dos 2 blocos (custo total controlado de ~192 chars URL-encoded somando os dois blocos).
  - Listas de categorias na visão dupla: **sem barras de 5 blocos Unicode** (`[██░░░]`, que custam ~51 chars URL-encoded por linha); usa hífen ASCII simples (`- Nome: R$ X,XX livre` / `- Nome: -R$ X,XX estourou`) mantendo escaneabilidade limpa e folga de >1.200 chars abaixo do teto seguro.
  - Rodapé de alertas: separado por linha em branco; `🚨 *ALERTA:*` / `⚠️ *CUIDADO:*` / `🔥 Mantenha o foco!` seguido (quando aplicável) por `⚠️ *Sincronização Open Finance:*` com 1 linha por cartão afetado.

## Layout & Spacing

### 1. Card pendente em `/revisao` (`360px`–`430px` mobile; `max-width: 680px` desktop)
- **Zero mudança estrutural:** mantém as exatas 3 faixas de `.tx-card` (`tx-meta-row`, `tx-desc`, `tx-controls`) e o rodapé fixo `.sticky-footer`.
- **Ordem fixa dentro de `.tx-pills` em `/revisao`:**
  1. Pill do cartão (`.pill-santander` ou `.pill-itau`)
  2. Data + fatura (`.tx-date`: `09/12 · Fat. 2027-01` — ou apenas `09/12` se `invoice_date` for nulo)
  3. Pill de próxima fatura (`.pill-next-invoice`: `Próx. fatura` — **somente** quando `invoice_month > current_cycle_month` em BRT)
  4. Pill de parcela (`.pill-installment`: `1/3` — opcional)
  5. Pill de projeção (`.pill-projected`: `Projetada` — opcional, somente se `tx.is_projected === true`)
  6. Pill de estorno (`.pill-refund`: `Estorno` — opcional, se `amount_cents < 0`)
  7. Pill de alteração manual (`.pill-modified`: `Alterada` — opcional, se categoria trocada antes de salvar)
- **Quebra responsiva em `360px`:** `.tx-pills` já usa `display: flex; flex-wrap: wrap; gap: 6px;`, e `.tx-amount` usa `white-space: nowrap; flex-shrink: 0;` à direita. Quando o card acumula cartão + `09/12 · Fat. 2027-01` + `Próx. fatura` + `1/3`, os pills extras fluem naturalmente para a segunda linha dentro de `.tx-pills` sem espremer nem cortar o valor em `R$`.
- **Alinhamento vertical de `.tx-meta-row`:** mantém `align-items: center` (ou `flex-start` se desejado, preservando o padrão atual de `SHARED_STYLES` sem quebrar `/transacoes`).

### 2. Escaneabilidade mobile no Telegram (tela de `390px`)
- Cada bloco da visão dupla ocupa um bloco visual autocontido separado por exatamente **1 linha em branco** (`\n\n`).
- Linhas de resumo agrupam métricas correlatas com separador `·` (`💵 Saldo: R$ 13.179,50 · ⏳ 32d · 🎯 R$ 411,85/dia`) para reduzir altura vertical da mensagem e evitar rolagem excessiva no celular.
- O bloco de Alerta de Saúde Open Finance fica no **rodapé** da mensagem (ponto onde o Telegram posiciona a rolagem ao abrir a conversa de uma mensagem longa) e tem largura de 1 linha por cartão afetado.

## Elevation & Depth

Sem alterações. Mantém rigorosamente as camadas tonais de E05/E06 (`--bg-canvas` → `--surface-card` → `--surface-inset`).

## Shapes

Sem alterações. `.pill-next-invoice` herda `--rounded-full` (`9999px`) como todos os demais pills.

## Components

### 1. Pill de Próxima Fatura (`pill-next-invoice`)
- **Seletor CSS (em `SHARED_STYLES`):**
  ```css
  .pill-next-invoice {
    background: var(--projected-bg);
    color: var(--projected-text);
    border: 1px solid var(--projected-border);
  }
  ```
- **Condição de renderização:** exibido exclusivamente em `/revisao` quando `invoiceMonth` (`YYYY-MM` extraído de `tx.invoice_date`) é estritamente maior (`>`) que `currentCycleMonth` em BRT (`UTC-3`).
- **Estados:**
  - Card normal: aparência azul-gelo nítida (`#7DD3FC` sobre `#132B3E` com borda `#1E4A6B`).
  - Card modificado (`.tx-card.modified`): permanece inalterado ao lado de `.pill-modified` (`Alterada`).
  - Card ignorado (`.tx-card.ignored`): herda `opacity: 0.55` do container do card (sem tachado — apenas `.tx-desc` e `.tx-amount` recebem `line-through`).

### 2. Metadado de Data + Fatura em `/revisao` (`review-card-date-meta`)
- **Formato:** `${formatShortDate(tx.date)} · Fat. ${invoiceMonth}` (ex.: `09/12 · Fat. 2027-01`).
- **Regra de extração de `invoiceMonth`:** extrair `YYYY-MM` diretamente dos primeiros 7 caracteres ISO de `tx.invoice_date` (`^\d{4}-\d{2}$`) — **nunca** aplicar deslocamento `-3h` em `invoice_date`, espelhando `_format_invoice_month()` em `src/app/api/transactions.py` e evitando deslocamento indevido de mês caso uma fatura esteja gravada no dia `01` em UTC.
- **Fallback:** se `tx.invoice_date` estiver ausente ou inválido, renderizar apenas `formatShortDate(tx.date)` (sem `· Fat.` órfão e sem pill `Próx. fatura`).

## Do's and Don'ts

| Fazer | Evitar |
| --- | --- |
| Usar exatamente `dd/mm · Fat. YYYY-MM` em `/revisao`, espelhando `/transacoes` | Inventar outro formato como `(Fatura Jan/27)` quebrando consistência entre abas |
| Mostrar o pill `Próx. fatura` apenas quando `invoice_month > current_cycle_month` | Colocar um pill `Fatura atual` em todos os cards poluindo os dias 1–8 e 11–31 |
| Reaproveitar os tokens `--projected-bg` / `--projected-text` / `--projected-border` | Criar novas cores ou usar amarelo/vermelho para a próxima fatura |
| Manter `/transacoes`, `/limites` e o SSR de `/revisao` 100% intocados | Embutir transações ou competências no HTML SSR de `/revisao` |
| Usar bullets `-` simples na lista de categorias da visão dupla no Telegram | Repetir barras `[██░░░]` nas 17 categorias duas vezes explodindo a URL do CallMeBot |
| Manter o alerta de saúde Open Finance no rodapé com prioridade máxima sob compactação | Cortar a mensagem no meio de uma linha (`text[:N]`) ou descartar o alerta de saúde |
