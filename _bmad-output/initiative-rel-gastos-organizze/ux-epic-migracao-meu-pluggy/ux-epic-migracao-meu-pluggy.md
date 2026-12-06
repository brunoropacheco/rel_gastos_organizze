---
title: "Epic UX Design — Páginas Mobile-First de Revisão de Categorias e Limites (E05)"
template: ux-epic
version: 1.1.0
status: final
created: "2026-12-03"
updated: "2026-12-06"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-v1/prd-v1.md
  - src/app/api/limits.py
  - src/app/api/web_shell.py
  - src/app/api/reports.py
  - src/app/services/intel_service.py
---

# Epic UX Design — Páginas Mobile-First de Revisão de Categorias e Limites (E05)

## Table of Contents

- [Context and inherited system](#context-and-inherited-system) — épico E05, UI `/limites` existente e criação do `DESIGN.md`
- [Screens and IA](#screens-and-ia) — barra de abas compartilhada, Revisão de Categorias e Limites Mensais
- [Flows and journeys](#flows-and-journeys) — revisão noturna em lote e ajuste de limites no celular
- [States and edge cases](#states-and-edge-cases) — matriz de estados, estornos, erro 401/rede e envio em lote
- [Component and visual deltas](#component-and-visual-deltas) — tokens dark slate e ergonomia mobile-first
- [Microcopy and accessibility](#microcopy-and-accessibility) — tom direto em português e piso de toque/leitura
- [Mockups and visual references](#mockups-and-visual-references) — protótipo HTML interativo promovido
- [System impact and deferred](#system-impact-and-deferred) — impacto no sistema visual e itens adiados
- [Open questions](#open-questions) — encerramento sem pendências bloqueantes

## Context and inherited system

- **Épico de origem:** [Epic PRD — Migração Organizze para Meu Pluggy](../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md) (`v1.2.0`) — cobre normalização de sinais e estornos reais (`E05-FR-04`), de-para estático inicial (`E05-FR-06`), ciclo de vida e imutabilidade pós-revisão (`E05-FR-07`), revisão, reclassificação, descarte e relatório sob demanda na página web (`E05-FR-09`), proteção de acesso (`E05-FR-10`), cadência com varredura horária silenciosa + relatório sob demanda (`E05-FR-11`) e jornada mobile-first (`E05-UJ-2`).
- **UI existente analisada e evoluída:** [limits.py](../../../src/app/api/limits.py) (`/limites`) — tema escuro slate (`#0F172A` / `#1E293B` / `#38BDF8`) com as 17 categorias fixas de [intel_service.py](../../../src/app/services/intel_service.py) — consolidado em [web_shell.py](../../../src/app/api/web_shell.py) e integrado ao disparo sob demanda em [reports.py](../../../src/app/api/reports.py) (PR #31).
- **Sistema visual:** Como a iniciativa ainda não possuía `DESIGN.md`, este run cria o contrato de tokens em [DESIGN.md](./DESIGN.md) (evoluindo o tema escuro atual, sem referências a "Organizze") e o contrato completo de telas, fluxos e estados em [EXPERIENCE.md](./EXPERIENCE.md). Em qualquer divergência, os documentos escritos prevalecem sobre os mockups.

## Screens and IA

Inventário consolidado em [EXPERIENCE.md#information-architecture](./EXPERIENCE.md#information-architecture):

| Superfície | Acessada a partir de | Propósito | Cobre FRs |
| --- | --- | --- | --- |
| **Barra de Abas Compartilhada** (`Revisão` \| `Limites`) | Fixa no topo de ambas as telas | Alternância em 1 toque com contador de pendentes na aba `Revisão` | `E05-FR-09` |
| **Revisão de Categorias** | Aba `Revisão` / URL direta | Fila de transações `pendentes` com sugestão do de-para, troca entre as 17 categorias exatas, toggle `Ignorar`, envio em lote (`Salvar tudo`) e botão sob demanda **"Gerar relatório no Telegram"** (`POST /api/reports/telegram`) | `E05-FR-04`, `E05-FR-06`, `E05-FR-07`, `E05-FR-09`, `E05-FR-10`, `E05-FR-11` |
| **Limites Mensais** | Aba `Limites` / `/limites` | Edição das 17 categorias com nomes exatos, soma total dinâmica e salvamento em lote | Herdado `FR-09` + alinhamento E05 |

## Flows and journeys

Detalhados em [EXPERIENCE.md#key-flows](./EXPERIENCE.md#key-flows):

- **Fluxo 1 — Revisão noturna em lote no celular (`E05-UJ-2`):** Bruno abre a fila de pendentes, ajusta apenas os `<select>` cuja sugestão do Pluggy precisa mudar, marca `Ignorar` se houver lançamento atípico e toca em **Salvar tudo** no rodapé fixo, zerando a fila.
- **Fluxo 2 — Ajuste de limites mensais:** Alternância via aba superior para `Limites`, edição com teclado decimal e recálculo imediato da soma total antes de **Salvar limites**.
- **Fluxo 3 — Disparo instantâneo do relatório no Telegram em `/revisao` (`E05-UJ-2`):** A qualquer momento em `/revisao`, Bruno toca em **Gerar relatório no Telegram**; a tela reaproveita a chave de acesso (rodapé, desbloqueio ou `localStorage`), trava o botão com `Enviando relatório...`, chama `POST /api/reports/telegram` e exibe o banner verde `Relatório enviado ao Telegram.` ou feedback claro em caso de erro.

## States and edge cases

Matriz completa e storyboard `K0 -> K1 -> K2` em [EXPERIENCE.md#state-patterns](./EXPERIENCE.md#state-patterns), cobrindo carregamento (skeleton), fila populada, estorno negativo destacado, card marcado para ignorar, fila vazia (com subtítulo atualizado `"Os próximos gastos aparecem aqui após a próxima sincronização horária."`), envio em lote com bloqueio anti-duplo-clique, disparo do relatório no Telegram (chave ausente, estado `Enviando relatório...` com trava anti-duplo-clique, sucesso `200`, concorrência `409`, falha do Telegram `502`/`500` e rede), erro 401/403 preservando escolhas, validação de limite e falha de rede.

Decisões fechadas com o Bruno:
- **Persistência local da chave:** opção **"Lembrar neste aparelho"** via `localStorage` compartilhada entre `Revisão` e `Limites` (desmarcar remove a chave salva).
- **Envio em lote (`Salvar tudo`):** envia todos os cards pendentes visíveis na tela de uma só vez (`confirmada` com a categoria do `<select>` para todos os cards, exceto os marcados com `Ignorar` → `ignorada`).

## Component and visual deltas

Tokens de cor, tipografia, espaçamento e componentes especificados em [DESIGN.md](./DESIGN.md) e regras comportamentais em [EXPERIENCE.md#component-patterns](./EXPERIENCE.md#component-patterns):

- Herda integralmente a paleta escura slate de `/limites` (`{colors.bg-canvas}`, `{colors.surface-card}`, `{colors.accent-primary}`), adicionando pills de cartão (`{colors.card-santander-text}`, `{colors.card-itau-text}`), destaque verde para estornos (`{colors.success-text}` / `{colors.success-bg}`), badge discreto de item alterado (`{colors.warning-text}`), `<select>` nativo `>= 44px` com `16px` de fonte para mobile, rodapé fixo de salvamento em lote e botão secundário outline `button-report` (`.btn-report`, largura total, `min-height: 44px`, borda/texto `{colors.accent-primary}`, hover `{colors.accent-tint}`) acima da área de feedback/conteúdo em `/revisao`.

## Microcopy and accessibility

Tabela de microcopy (`Fazer / Evitar`) e piso de ergonomia mobile (`>= 44px` de toque, `font-size: 16px` em inputs/selects no Safari iOS, `tabular-nums`, `role="alert"`) registrados em [EXPERIENCE.md#voice-and-tone](./EXPERIENCE.md#voice-and-tone) e [EXPERIENCE.md#accessibility-floor](./EXPERIENCE.md#accessibility-floor).

## Mockups and visual references

- **Protótipo interativo promovido:** [mockups/key-revisao-e-limites.html](./mockups/key-revisao-e-limites.html) — vinculado em [EXPERIENCE.md#information-architecture](./EXPERIENCE.md#information-architecture); demonstra as duas telas (`Revisão` e `Limites`) integradas pela barra de abas, seletor de 5 estados (`Normal`, `Fila vazia`, `Carregando`, `Erro 401`, `Sem conexão`) e alternância de viewport (`Celular 390px` / `Desktop 680px`), aplicando os tokens de [DESIGN.md](./DESIGN.md) e a microcopy de [EXPERIENCE.md](./EXPERIENCE.md). Em caso de divergência, os contratos escritos prevalecem sobre o mockup.

## System impact and deferred

- **Impacto no sistema:** Como é o primeiro `DESIGN.md` da iniciativa, seus tokens e a barra de abas compartilhada (`Revisão` | `Limites`) passam a servir de base visual caso novas telas sejam adicionadas em épicos futuros (como conciliação Apple Wallet).
- **Itens adiados:** Filtros por mês/cartão na tela web, edição retroativa de transações já confirmadas e exibição de nomes amigáveis nas categorias (mantidos os 17 códigos exatos do Bruno).

## Open questions

Nenhuma questão em aberto — todas as decisões de fluxo, persistência local da chave, envio em lote, microcopy e layout das duas telas foram confirmadas pelo Bruno.
