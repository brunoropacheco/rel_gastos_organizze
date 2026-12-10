---
id: 1
type: story
title: "Navegação em 3 abas e consulta filtrada de transações revisadas"
parent: epic-historico-transacoes
covers: [R1, R2, R3, R4, R5]
after: []
refined: true
hitl: false
risk: medium
---

# Navegação em 3 abas e consulta filtrada de transações revisadas

## Description

Esta story evolui o shell web mobile-first compartilhado do Co-Piloto Financeiro para uma barra superior de 3 abas (`Revisão` | `Transações` | `Limites`) e entrega a nova tela `/transacoes` respaldada pelo endpoint autenticado `GET /api/transactions`. Ela habilita a consulta filtrada e paginada do histórico de transações Pluggy já revisadas (`confirmada` e `ignorada`) dos cartões Santander AA e Itaú Azul com seleção padrão inteligente de fatura em BRT e isolamento total de itens `pendente` e `source="webhook"`, estabelecendo a superfície e os cards prontos para a edição retroativa inline da Story 2.

## Requirements

1. **Navegação compartilhada em 3 abas e shell SSR limpo de `/transacoes`** (R1, R5 / E06-FR-01, E06-FR-08, AD-2)
   **Given** existem transações revisadas persistidas no banco e o usuário acessa `/revisao`, `/transacoes` ou `/limites` em viewport mobile (`360px`–`430px`) ou desktop (`max-width: 680px`)
   **When** cada página HTML é renderizada
   **Then** todas as três páginas exibem a barra superior fixa em 3 colunas iguais (`1fr 1fr 1fr`, `min-height: 48px`) na ordem `Revisão` (`/revisao`, mantendo o badge numérico `#pending-badge` apenas nessa aba) → `Transações` (`/transacoes`) → `Limites` (`/limites`), em linha única sem overflow horizontal e com `aria-current="page"` na aba ativa
   **And** o HTML entregue por `GET /transacoes` retorna `200 text/html` sem nenhuma descrição, valor ou fatura do banco embutido no SSR (`E06-INV-1`), sem URLs externas (`http://`/`https://`), sem menções a `"Organizze"`, sem `.sticky-footer` e sem qualquer totalizador monetário agregado (`E06-OQ-2`)
   **And** `/` continua redirecionando (`307`) para `/revisao`, que permanece dedicada exclusivamente à fila `pendente`.

2. **Autenticação compartilhada `X-API-Key` e estados de desbloqueio** (R5 / E06-FR-08, AD-2, AD-7)
   **Given** um cliente consulta `GET /api/transactions` sem cabeçalho `X-API-Key` ou com chave incorreta, ou o navegador abre `/transacoes` sem chave válida em `localStorage` (`copiloto_api_key`) ou após clicar em `Trocar chave`
   **When** a chamada à API ou a inicialização da página executa
   **Then** `GET /api/transactions` responde `403` quando `X-API-Key` está ausente e `401` quando a chave é inválida, sem vazar credenciais em logs ou respostas
   **And** a tela `/transacoes` oculta filtros e lista e exibe o painel de desbloqueio com `<input type="password">` (`font-size: 16px`), checkbox `"Lembrar neste aparelho"` compartilhado com `/revisao` e `/limites` e botão `"Carregar transações"`, retornando ao desbloqueio com alerta claro (`role="alert"`) em erro `401`/`403` e carregando automaticamente a listagem quando uma chave válida já está salva.

3. **Isolamento de escopo, ordenação determinística e metadados dos cards revisados** (R2, R4 / E06-FR-02, E06-FR-04, AD-1, AD-3, AD-5)
   **Given** o banco contém transações `pluggy` e `pluggy_projected` com status `confirmada` e `ignorada` (incluindo compra à vista, parcela projetada `N/T` do Santander AA, estorno negativo `amount_cents < 0`, item ignorado sem `category_name` válido salvo e lançamentos em diferentes faturas), além de transações `pendente` e registros `source="webhook"`
   **When** `GET /api/transactions` é chamado com `X-API-Key` válida e renderizado em `/transacoes`
   **Then** apenas transações de `PLUGGY_SOURCES` (`pluggy`, `pluggy_projected`) dos cartões `santander_aa` e `itau_azul` com `review_status` em `("confirmada", "ignorada")` entram em `items`, `total_count`, `available_invoices` e `has_any_reviewed`, excluindo integralmente `pendente` e `source="webhook"`
   **And** os itens são ordenados de forma determinística por `date DESC, id DESC`, serializando datetimes em ISO-8601 UTC (`+00:00`), `amount_cents` inteiro assinado, `invoice_month` (`YYYY-MM` ou `null`), `card_label`, `is_projected`, `suggested_category`, `category_name` (com fallback para `suggested_category` válido ou `"outros"` + `category_is_fallback: true` em item `ignorada` sem categoria válida) e sem nenhum campo de totalizador monetário agregado
   **And** na tela `/transacoes`, cada card exibe cartão, data `dd/mm · Fat. YYYY-MM`, parcela `N/T` e selo `Projetada` quando aplicável, valor BRL em `tabular-nums` (estorno negativo em verde com badge `Estorno`), descrição completa sem truncamento, badge `Confirmada` ou `Ignorada` — destacando itens `ignorada` com filete lateral vermelho, valor tachado/atenuado, descrição legível e micro-pista `"Sugestão original: <categoria>"` quando `category_is_fallback` for `true`.

4. **Padrão inteligente de fatura BRT e lista dinâmica de faturas disponíveis** (R3 / E06-FR-03, AD-3, AD-5)
   **Given** três cenários de base: (a) existem transações revisadas no ciclo atual em BRT (`get_current_cycle_month()`) e em meses anteriores; (b) o ciclo atual em BRT possui apenas itens `pendente` enquanto um mês anterior possui revisadas; e (c) não existe nenhuma transação revisada no banco
   **When** `GET /api/transactions` é chamado sem o parâmetro `invoice_month` (abertura padrão de `/transacoes`)
   **Then** a API retorna `current_cycle_month` (BRT), `available_invoices` contendo apenas os meses `YYYY-MM` distintos existentes para Pluggy revisadas com `invoice_date IS NOT NULL` ordenados do mais recente ao mais antigo, e aplica `applied_invoice_month` igual ao ciclo atual BRT no cenário (a), à fatura mais recente disponível (`available_invoices[0]`) no cenário (b) e a `null` com `has_any_reviewed: false` no cenário (c)
   **And** no cenário (c) a tela exibe o estado vazio global (`"Nenhuma transação revisada ainda."` + CTA `"Ir para Revisão"` para `/revisao`), enquanto nos cenários (a) e (b) o `<select>` de fatura sincroniza com `applied_invoice_month` rotulando o ciclo vigente e oferecendo `"Todas as faturas"` (`invoice_month="all"`).

5. **Filtros combináveis (`AND`), recorte de status revisado e validação estrita (`422`)** (R3, R4, R5 / E06-FR-03, E06-FR-04, E06-FR-08, AD-3, AD-5)
   **Given** o usuário combina filtros em `/transacoes` ou envia query params a `GET /api/transactions` (`q`, `category`, `invoice_month`, `card_key`, `review_status`, `limit`, `offset`)
   **When** filtros válidos ou inválidos são submetidos (incluindo busca com espaços nas bordas, maiúsculas/minúsculas ou caracteres `%`/`_`; `invoice_month="all"` contendo revisada com `invoice_date IS NULL`; ou valores inválidos como `review_status="pendente"`, `category` fora das 17 chaves, `card_key` desconhecido, `invoice_month` malformado `2026-13`/`abc`, `limit=0`, `limit=201` ou `offset=-1`)
   **Then** todos os filtros válidos informados são aplicados em conjunção (`AND`) com busca substring case-insensitive escapada (`autoescape=True`), rejeitando qualquer parâmetro inválido com `422 Unprocessable Entity`
   **And** registros com `invoice_date IS NULL` ficam fora de `available_invoices` e de filtros `YYYY-MM`, porém permanecem acessíveis sob `invoice_month="all"` (`invoice_month: null`)
   **And** na UI, a busca aplica debounce de `300ms` (imediato em `Enter` ou clique no botão limpar `×`) com proteção contra race condition (`requestSeq`) sem perder foco do input, o controle segmentado oferece exclusivamente `Todas revisadas` (padrão) | `Confirmadas` | `Ignoradas` com `aria-pressed`, todos os filtros respeitam `min-height: 44px` e `font-size: 16px`, `"Limpar filtros"` aparece somente quando há filtro diferente do padrão e o estado vazio pós-filtro exibe `"Nenhuma transação encontrada."` com botão `"Limpar filtros"`.

6. **Paginação incremental (`limit`/`offset`) e contagem sem totalizador monetário** (R3 / E06-FR-03, AD-3)
   **Given** um recorte filtrado possui mais transações revisadas do que o limite por página (padrão `limit=50`, máximo `200`)
   **When** a primeira página (`offset=0`) é carregada e o usuário aciona `"Carregar mais transações"` (`offset += limit`)
   **Then** a API retorna `total_count` exato do recorte, `limit`, `offset` e `has_more` coerentes com o restante da listagem
   **And** a barra de resultados (`aria-live="polite"`) exibe exclusivamente a contagem numérica (`"1 transação"`, `"N transações"` ou `"Mostrando X de Y transações"`, nunca valores em `R$`)
   **And** ao carregar mais, o botão trava em `"Carregando mais..."` contra duplo clique, anexa os novos itens preservando a posição de rolagem e, em falha de rede, mantém os itens já exibidos com banner vermelho permitindo nova tentativa.

## Boundaries

- Must not change: tabela `transactions` e revisão Alembic `9b7d2e4c1a80` (zero migração no E06, `AD-5`); contratos existentes de `TransactionCreate`/`TransactionResponse` em `schemas/transaction.py` e `POST /api/webhooks/transactions`; funcionamento e testes de `/revisao`, `GET /api/reviews/pending`, `POST /api/reviews/batch` (`409 Conflict`), `/limites`, `GET/PUT /api/limits` e `POST /api/reports/telegram`; lógica de `sync_service.py` e `intel_service.py`; conjunto exato das 17 chaves de `FALLBACK_LIMITS`.
- Fora desta story: endpoint `PATCH /api/transactions/{transaction_id}`, controles interativos de salvamento inline (`Salvar categoria`, `Ignorar`, `Restaurar`), log `transaction_retroactive_edit` e testes integrados de mutação com burn-rate/sync (Story 2); totalizador monetário agregado (`E06-OQ-2`); visão dupla de fatura nos dias 9 e 10 (`E07` / `E06-OQ-1`).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-historico-transacoes/epic-historico-transacoes.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md, section Requirements (E06-FR-01..04, E06-FR-08) and Rules, edge cases and failure modes
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/ux-epic-historico-transacoes.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/DESIGN.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#information-architecture
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#key-flows
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#state-patterns
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#component-patterns
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#voice-and-tone
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md#accessibility-floor
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-historico-transacoes/arch-epic-historico-transacoes.md, section Story seam contracts, Data schema and migrations and Invariants and decisions (AD-1, AD-2, AD-3, AD-5, AD-7)

## Notes

- Decision herdada do épico (2026-12-07): Paginação simples `limit=50` (máx. `200`) + `offset=0` com `total_count` e `has_more` (`AD-3`, fecha `E06-OQ-3`); totalizador monetário (`E06-OQ-2`) explicitamente excluído da resposta JSON e da interface.
- Nota de implementação (`AD-1`, `AD-5`): preservar integralmente `TransactionCreate` e `TransactionResponse` em `src/app/schemas/transaction.py` (consumidos por `webhooks.py`) e usar queries SQLAlchemy portáteis (`extract`, `func.lower(...).contains(..., autoescape=True)`, `func.count`) compatíveis com PostgreSQL e SQLite em memória.
