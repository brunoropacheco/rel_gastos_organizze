---
name: "Co-Piloto Financeiro — Revisão de Categorias e Limites (E05)"
status: final
sources:
  - ../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
  - ./DESIGN.md
  - ../../../src/app/api/limits.py
updated: "2026-12-04"
---

# Experience Spine — Revisão de Categorias e Limites (E05)

## Foundation

Aplicação web pessoal, mobile-first (otimizada para uso noturno com uma mão no celular, com boa leitura em desktop até `680px`), composta por duas telas irmãs unidas por uma barra fixa de navegação: **Revisão** (nova fila de transações `pendentes` do Meu Pluggy) e **Limites** (evolução da tela `/limites` existente, removendo referências ao "Organizze"). Visual regido por [DESIGN.md](./DESIGN.md). Este contrato (`EXPERIENCE.md` + `DESIGN.md`) prevalece sobre qualquer detalhe dos mockups em caso de conflito.

## Information Architecture

| Superfície | Acessada a partir de | Propósito | Cobre FRs |
| --- | --- | --- | --- |
| **Barra de Abas Compartilhada** (`Revisão` \| `Limites`) | Fixa no topo de ambas as telas | Alternar em 1 toque entre revisão noturna de transações e ajuste de limites mensais; exibe contador de pendentes na aba `Revisão` | `E05-FR-09` |
| **Revisão de Categorias** (nova tela) | Aba `Revisão` / URL direta | Listar transações `pendentes` (fatura atual e próximas) com categoria sugerida pelo de-para, permitir trocar entre as 17 categorias ou marcar `Ignorar`, e salvar tudo em lote no final | `E05-FR-04`, `E05-FR-06`, `E05-FR-07`, `E05-FR-09`, `E05-FR-10` |
| **Limites Mensais** (tela `/limites` evoluída) | Aba `Limites` / URL `/limites` | Editar os limites mensais das 17 categorias fixas com soma total dinâmica em tempo real e salvar em lote | Herdado `FR-09` + alinhamento visual E05 |
| **Seção de Chave de Acesso Compartilhada** | Tela de desbloqueio (1º acesso sem chave salva) e rodapé fixo de ambas as telas | Informar a `API Key` exigida na leitura (`GET /api/reviews/pending`) e nas mutações (`POST /api/reviews/batch`, `PUT /api/limits`), com opção **"Lembrar neste aparelho"** (`localStorage`) para carregamento automático nas próximas visitas; desmarcar limpa a chave salva | `E05-FR-10` |

Sem menu lateral, sem filtros de busca/mês e sem histórico na tela de revisão (conforme recorte do [Epic PRD](../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md#context)).

→ Referência visual interativa promovida: [mockups/key-revisao-e-limites.html](./mockups/key-revisao-e-limites.html) (ilustra `Revisão` e `Limites` integradas pela barra de abas, toggle mobile 390px / desktop 680px e alternância entre os 5 estados principais). Os contratos escritos (`EXPERIENCE.md` + `DESIGN.md`) prevalecem em caso de conflito.

## Key Flows

### Fluxo 1 — Revisão noturna em lote no celular (`E05-UJ-2`)
*Protagonista:* Bruno, no celular ao final do dia, com 5–10 lançamentos pendentes sincronizados pelo Meu Pluggy.

1. Bruno abre a tela **Revisão** no celular (`/` redireciona para `/revisao`; o HTML não embute transações):
   - Se já houver chave salva em `localStorage` (**"Lembrar neste aparelho"**), a fila carrega automaticamente via `GET /api/reviews/pending` com `X-API-Key` e a barra fixa no topo destaca a aba `Revisão` com o total de itens (ex.: `6`).
   - No primeiro acesso em um aparelho sem chave salva, a tela exibe um estado limpo de desbloqueio (*"Informe sua chave de acesso para carregar a fila"*, checkbox **"Lembrar neste aparelho"** e botão `Carregar fila`) para autenticar a leitura (`E05-FR-10`, `AD-6`).
2. Cada lançamento `pendente` aparece como um card em ordem cronológica (mais recentes primeiro) com pill do cartão (`Santander AA` ou `Itaú Azul`), data, pill de parcela (`2/6`) quando aplicável, valor em BRL (estornos em verde `{colors.success-text}` + pill `Estorno`), descrição completa e o `<select>` já pré-selecionado na sugestão do de-para — cobrindo de-para estático inicial (`E05-FR-06`) e revisão na página web (`E05-FR-09`).
3. Bruno percorre os cards de cima para baixo:
   - Nos itens cuja sugestão do Pluggy está correta, não precisa tocar em nada — todos os cards visíveis entram prontos para confirmação no lote.
   - Nos itens com categoria errada, toca no `<select>` e escolhe uma das 17 categorias exatas; o card exibe um indicador discreto `Alterada` (`E05-FR-09`).
   - Se houver um lançamento atípico que não deve entrar no cálculo, toca em **Ignorar**; o card fica esmaecido com texto riscado e o botão muda para `Desfazer` (`E05-FR-09`).
4. O rodapé fixo atualiza o resumo ao vivo (ex.: `5 confirmar · 1 ignorar`) acima do botão primário **Salvar tudo**.
5. A chave de acesso já vem preenchida automaticamente quando **"Lembrar neste aparelho"** foi marcado anteriormente (ou Bruno a informa uma vez); ao tocar em **Salvar tudo**, toda a fila pendente visível é enviada em lote — cobrindo proteção de acesso (`E05-FR-10`).
6. **Clímax:** O botão muda para `Salvando...`, os itens confirmados e ignorados são gravados de forma idempotente — cobrindo ciclo de vida e imutabilidade pós-revisão (`E05-FR-07`) —, a fila atualiza para o estado vazio `Tudo revisado por hoje.` e uma confirmação verde informa `6 lançamentos salvos (5 confirmados, 1 ignorado).`.

**Recuperação em erro:**
- *Chave ausente ou HTTP 401/403:* nenhum item é descartado da tela; as seleções e marcações de `Ignorar` feitas pelo Bruno permanecem intactas, o campo de chave recebe destaque em vermelho e mensagem clara `Chave de acesso inválida. Verifique e tente novamente.` (`E05-FR-10`).
- *Falha de rede / timeout:* todas as seleções na tela são preservadas; banner de erro exibe `Sem conexão com o servidor. Suas alterações continuam aqui — toque em Salvar tudo para tentar novamente.`.

### Fluxo 2 — Ajuste de limites mensais no celular
*Protagonista:* Bruno, ajustando o orçamento mensal das 17 categorias e conferindo o teto total.

1. Na mesma barra superior, Bruno toca na aba **Limites** (se houver alterações não salvas na Revisão, exibe aviso suave antes de sair ou preserva na sessão).
2. A tela exibe as 17 categorias com seus nomes exatos e valores atuais em R$ com teclado numérico (`inputmode="decimal"`).
3. Ao digitar qualquer valor, a caixa **Soma Total Mensal** no topo/rodapé fixo recalcula instantaneamente em BRL tabular.
4. Bruno toca em **Salvar limites** (usando a mesma chave de acesso).
5. **Clímax:** Feedback verde `Limites salvos!` confirma a persistência sem perder a posição na página.

## State Patterns

| Estado | Superfície | Tratamento visual e comportamental |
| --- | --- | --- |
| **Desbloqueio inicial (sem chave salva)** | Revisão | Card limpo solicitando a chave de acesso (`Informe sua chave de acesso para carregar a fila`), checkbox `"Lembrar neste aparelho"` e botão `Carregar fila` — nenhuma transação é embutida no HTML nem exibida antes de autenticar `GET /api/reviews/pending` (`E05-FR-10`, `AD-6`). |
| **Carregamento inicial (`K1`)** | Revisão e Limites | 4 cards skeleton discretos (`{colors.surface-inset}` com pulso suave) e botão de salvar desabilitado até os dados chegarem. |
| **Populado — padrão (`K0`)** | Revisão | Lista vertical de cards pendentes; cada card pronto para confirmar com a categoria sugerida; rodapé fixo exibindo `N confirmar · M ignorar` e botão `Salvar tudo`. |
| **Estorno na fila** | Revisão | Valor negativo exibido como `-R$ 1.490,00` em `{colors.success-text}` acompanhado de pill `Estorno` (`{colors.success-bg}`) deixando evidente que o valor abaterá a categoria escolhida (`E05-FR-04`). |
| **Card marcado para ignorar** | Revisão | Opacidade `0.55`, descrição e valor riscados, `<select>` desabilitado, botão `Ignorar` alterna para `Desfazer` em `{colors.danger-bg}`/`{colors.danger-text}`. |
| **Fila vazia (`Empty`)** | Revisão | Card centralizado com ícone check simples em SVG, título `Tudo revisado por hoje.` e subtítulo `Os próximos gastos aparecem aqui após a varredura das 07h ou 22h.` + link discreto para `Ver Limites`. Rodapé de salvar oculto. |
| **Salvando em lote (`K1 Submit`)** | Revisão e Limites | Botão primário desabilitado com texto `Salvando...` e controles travados para evitar duplo envio (`E05-FR-07`). |
| **Sucesso pós-salvamento (`K2 Success`)** | Revisão / Limites | Revisão: banner verde `X lançamentos salvos (Y confirmados, Z ignorados).` + transição para fila vazia (ou itens recém-chegados se houver). Limites: banner verde `Limites salvos com sucesso!`. |
| **Chave inválida / não autorizada (`401/403`)** | Revisão e Limites | Banner vermelho `{colors.danger-bg}` + foco automático no campo da chave; **nunca limpa** as categorias escolhidas ou valores digitados (`E05-FR-10`). |
| **Validação de limite inválido** | Limites | Valor negativo, vazio inválido ou acima do teto destaca a linha específica em vermelho e mostra `Valor inválido em "<categoria>".` sem enviar a requisição. |
| **Offline / erro de servidor (`5xx` / rede)** | Revisão e Limites | Banner vermelho preservando todas as alterações locais + opção imediata de tentar novamente tocando no botão de salvar. |
| **Foco de teclado** | Revisão e Limites | Borda em `{colors.accent-primary}` (`2px` suave) visível em selects, inputs e botões. |

### Storyboard de keyframes — Revisão em lote
`K0 (Fila carregada: 6 pendentes com sugestões)` → `K0b (Bruno altera 2 selects → badge "Alterada" e marca 1 "Ignorar" → card esmaecido; rodapé atualiza para "5 confirmar · 1 ignorar")` → `K1 (Toque em "Salvar tudo" → botão desabilitado "Salvando...")` → `K2a (Sucesso: banner verde + estado vazio "Tudo revisado por hoje.")` **ou** `K2b (Erro 401/rede: banner vermelho + escolhas preservadas para reenvio)`.

## Component Patterns

| Componente | Uso | Regras comportamentais |
| --- | --- | --- |
| **Barra de abas fixa** | Topo de `Revisão` e `Limites` | 2 abas iguais (`Revisão` com badge numérico quando > 0; `Limites`). Mantém a chave preenchida disponível entre as telas. |
| **Card de transação pendente** | `Revisão` | Mostra: pill do cartão (`Santander AA` / `Itaú Azul`), data (`dd/mm`), pill de parcela (`2/6`) quando `total_installments > 1`, valor BRL tabular (com `-R$` + pill `Estorno` se negativo), descrição integral, `<select>` das 17 categorias exatas e botão toggle `Ignorar` / `Desfazer`. |
| **Seletor de categoria (`<select>`)** | `Revisão` | Usa `<select>` nativo (abre roda/sheet nativo do iOS e Android — mais rápido e acessível no celular do que dropdown customizado), `font-size: 16px` (evita auto-zoom do Safari iOS), altura mínima `44px`, listado com os 17 nomes exatos em ordem alfabética. |
| **Toggle `Ignorar` / `Desfazer`** | `Revisão` | Alterna estado local do card sem confirmação modal (já que nada é enviado até `Salvar tudo`, permitindo desfazer com 1 toque). |
| **Linha de limite** | `Limites` | Label exata da categoria + campo numérico com prefixo `R$`, `inputmode="decimal"`, `font-size: 16px`, altura mínima `44px`. Recalcula total a cada dígito. |
| **Barra fixa de salvamento** | Rodapé de `Revisão` e `Limites` | Fixa na base da viewport; exibe campo da chave de acesso com checkbox **"Lembrar neste aparelho"** (`localStorage` compartilhado entre as duas abas; desmarcar remove a chave salva), resumo ao vivo e botão primário único (`Salvar tudo` envia toda a fila pendente visível em lote / `Salvar limites` atualiza as 17 categorias). |

## Voice and Tone

Português direto, enxuto e sem exclamações exageradas nem jargão técnico de API.

| Fazer | Evitar |
| --- | --- |
| `"Tudo revisado por hoje."` | `"Parabéns! Nenhuma pendência encontrada no sistema!"` |
| `"5 confirmar · 1 ignorar"` | `"6 transações selecionadas para mutação em batch"` |
| `"Chave de acesso inválida. Verifique e tente novamente."` | `"HTTP 401 Unauthorized — WEBHOOK_API_KEY mismatch"` |
| `"Estorno"` (pill ao lado de `-R$ 1.490,00`) | `"Crédito negativo"` ou sinal sem destaque |
| `"Sem conexão. Suas escolhas continuam salvas na tela."` | `"Network error"` |
| Título: `"Limites Mensais"` / `"Revisão de Gastos"` | Qualquer menção a `"Organizze"` |

## Accessibility Floor

Postura pragmática de uso pessoal (sem cerimônia WCAG regulatória, mas garantindo leitura noturna confortável e operação segura no celular):

- Alvos de toque `>= 44px` de altura em todos os `<select>`, `<input>`, abas e botões.
- `font-size: 16px` em `<select>` e `<input>` no mobile para impedir o zoom automático indesejado do Safari iOS.
- Contraste legível em dark mode (`#F8FAFC` sobre `#0F172A`/`#141E33`; `#4ADE80` e `#F87171` sobre fundos escuros dedicados).
- Feedbacks de sucesso/erro marcados com `role="alert"` para leitura clara e imediata.
- Ordem de foco acompanhando o fluxo natural de cima para baixo.
