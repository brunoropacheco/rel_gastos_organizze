---
id: 2
type: story
title: "Página web mobile-first de revisão, reclassificação e descarte"
parent: epic-migracao-meu-pluggy
covers: [R6, R7, R8]
after: [1]
refined: true
hitl: false
risk: medium
---

# Página web mobile-first de revisão, reclassificação e descarte

## Description

Esta story entrega a interface web mobile-first unificada (`Revisão` e `Limites`, sem menções ao "Organizze") e os endpoints autenticados de revisão em lote, permitindo ao Bruno validar os gastos novos do Meu Pluggy no celular em menos de 2 minutos. Ela consome a fila de transações `pendentes` populada pela Story 1 e grava as decisões finais (`confirmada` ou `ignorada`) com auditoria imutável da categoria sugerida, habilitando o gate de revisão consumido pela Story 3.

## Requirements

1. **Redirecionamento raiz, shell unificado e proteção na leitura** (R6, R7 / E05-FR-09, E05-FR-10)
   **Given** o usuário acessa a aplicação em um navegador sem chave salva em `localStorage` ou envia requisição a `GET /api/reviews/pending` sem cabeçalho `X-API-Key` válido
   **When** abre `/` ou `/revisao`, ou consulta `GET /api/reviews/pending`
   **Then** `/` redireciona (`307`) para `/revisao`
   **And** o HTML entregue por `/revisao` não embute nenhuma transação, apresenta a barra fixa de abas (`Revisão` | `Limites`) no tema dark-slate sem qualquer menção a "Organizze" e exibe o estado de desbloqueio solicitando a chave com opção `"Lembrar neste aparelho"`
   **And** `GET /api/reviews/pending` rejeita chamadas sem chave válida com `401`/`403`.

2. **Listagem da fila pendente com isolamento de origem e destaque visual** (R6 / E05-FR-09)
   **Given** existem no banco transações Pluggy/projetadas `pendentes` da fatura atual e futuras (incluindo compras à vista, parceladas e um estorno negativo), além de transações `confirmadas`, `ignoradas`, de ciclos encerrados e de origem `webhook`
   **When** `GET /api/reviews/pending` é chamado com `X-API-Key` válida e renderizado na tela `/revisao` (mobile `390px` e desktop `680px`)
   **Then** apenas transações Pluggy/projetadas `pendentes` do ciclo atual BRT e futuros são retornadas em ordem cronológica decrescente (`date DESC, id DESC`), acompanhadas das 17 chaves exatas de categoria em ordem alfabética
   **And** cada card exibe pill do cartão (`Santander AA` / `Itaú Azul`), data, pill de parcela quando aplicável, valor em BRL tabular (estornos negativos em verde com pill `Estorno`), descrição completa, `<select>` nativo (`>= 44px`, `font-size: 16px`) pré-selecionado na sugestão do de-para e toggle `Ignorar` / `Desfazer`.

3. **Envio em lote atômico, idempotente e com auditoria do de-para (`E05-M2`)** (R6, R8 / E05-FR-09, E05-M2)
   **Given** Bruno mantém a sugestão de um item, altera a categoria de outro para outra das 17 chaves válidas (exibindo badge `Alterada`) e marca um terceiro como `Ignorar`, e toca em `Salvar tudo`
   **When** `POST /api/reviews/batch` processa o lote com `X-API-Key` válida (e caso o mesmo lote seja reenviado por duplo clique)
   **Then** todos os itens são atualizados atomicamente em uma única transação (`confirmada` ou `ignorada`) gravando `reviewed_at` em UTC e **preservando intacto** o valor original de `suggested_category` para medição de acurácia (`E05-KR-3`)
   **And** a fila atualiza exibindo o resumo salvo e transita para o estado vazio `"Tudo revisado por hoje."` quando zerada, enquanto o reenvio idêntico retorna `200 OK` sem erro nem duplicação.

4. **Validação de entrada, conflito pós-revisão e preservação de estado em erro** (R6, R7 / E05-FR-09, E05-FR-10)
   **Given** o cliente envia um lote com categoria fora das 17 fixas, lista vazia ou IDs duplicados; ou um ID inexistente/de origem `webhook`; ou uma mutação conflitante sobre item já `confirmada`/`ignorada`; ou uma `X-API-Key` inválida (inclusive uma chave expirada salva em `localStorage` ao abrir `/revisao`) ou ocorre erro `5xx`/falha de rede
   **When** `GET /api/reviews/pending` ou `POST /api/reviews/batch` recebe cada requisição
   **Then** a API retorna respectivamente `422`, `404`, `409 Conflict` (protegendo imutabilidade pós-revisão), `401`/`403` ou `5xx` sem gravação parcial no banco
   **And** na interface web, uma chave salva inválida retorna ao estado de desbloqueio com alerta claro, e diante de erro `401`/`403`, `5xx` ou falha de rede durante o salvamento todas as categorias escolhidas e marcações de `Ignorar` permanecem preservadas na tela com alerta acessível (`role="alert"`).

5. **Persistência local compartilhada da chave e aba `Limites` integrada** (R6, R7 / E05-FR-09, E05-FR-10)
   **Given** Bruno ativa `"Lembrar neste aparelho"` em `/revisao` e navega pela barra superior para `/limites` (e posteriormente testa um valor inválido, erro `401`/`403` ou desmarca a opção)
   **When** acessa `/limites`, consulta ou altera limites das 17 categorias e retorna a `/revisao`
   **Then** a chave salva em `localStorage` é reutilizada entre as duas abas (carregando automaticamente a fila em visitas seguintes) e removida imediatamente ao desmarcar a opção
   **And** `/limites` exibe as 17 categorias com nomes exatos, soma total dinâmica em tempo real, controles mobile-first (`>= 44px`, `font-size: 16px`, `inputmode="decimal"`, zero CDN e sem texto "Organizze"), destaca a linha com mensagem `Valor inválido em "<categoria>".` sem enviar em caso de valor inválido, preserva valores digitados em erro `401`/`403` e mantém compatibilidade integral com leitura e salvamento de limites.

## Boundaries

- Must not change: contrato HTTP e persistência de `GET /api/limits` e `PUT /api/limits`; conjunto exato das 17 chaves de categoria; regra de carregamento zero-CDN (HTML5 + CSS/JS inline); imutabilidade de `suggested_category` após criação pela Story 1.
- Fora desta story: filtros por mês/cartão ou histórico completo na página web; edição retroativa de transações já confirmadas; regras de ingestão Pluggy (Story 1) e cálculo de burn-rate/Telegram (Story 3).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-migracao-meu-pluggy/epic-migracao-meu-pluggy.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md, section Requirements (E05-FR-09, E05-FR-10) and Instrumentation (E05-M2)
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/DESIGN.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md#information-architecture
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md#key-flows
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md#state-patterns
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md#component-patterns
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md#voice-and-tone
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md#accessibility-floor
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/mockups/key-revisao-e-limites.html
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md, section Story seam contracts and Invariants and decisions (AD-1, AD-2, AD-4, AD-6)

## Notes

- Decision herdada do épico (2026-12-04): `AD-6` prevalece — `X-API-Key` obrigatória na leitura (`GET /api/reviews/pending`) e nas mutações (`POST /api/reviews/batch`), já refletido em `EXPERIENCE.md`. Em caso de divergência entre mockup e contratos escritos (`EXPERIENCE.md` + `DESIGN.md` + `AD-6`), prevalecem os contratos escritos.
