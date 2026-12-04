---
title: 'Página web mobile-first de revisão, reclassificação e descarte'
type: feature
ticket: 2
created: '2026-12-04'
status: built
baseline_revision: '61981684aca07f393b58614c34c4792d39f828c6'
route: oneshot
route_source: pinned
risk: medium
review: none
review_source: pinned
lenses_ran: []
review_loop_iteration: 0
context:
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/tickets/epic-migracao-meu-pluggy/tickets/story-pagina-web-mobile-first-de-revisao-reclassificacao-e-descart.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** As transações sincronizadas pelo Meu Pluggy nascem como `pendente` na base sem interface para o Bruno revisar, reclassificar entre as 17 categorias fixas ou ignorar em lote no celular, e a página `/limites` atual ainda exibe referências ao Organizze e não compartilha navegação ou chave com a fila de revisão.

**Approach:** Implementar os endpoints autenticados `GET /api/reviews/pending` e `POST /api/reviews/batch` (atômico, idempotente, com proteção `409 Conflict` pós-revisão e preservação imutável de `suggested_category`), redirecionar `/` (307) para `/revisao`, e entregar um shell HTML5 mobile-first dark-slate zero-CDN unificando `/revisao` (sem transações no SSR, desbloqueio inicial por `X-API-Key` e destaque de estornos/parcelas) e `/limites` com persistência opcional compartilhada da chave em `localStorage`.

</frozen-after-approval>

## Implementation Notes

Rota `oneshot` escolhida pelo usuário dando continuidade direta após validação local da Story 5.1.

- **Schemas e API de revisão:** Criados `src/app/schemas/review.py` e `src/app/api/reviews.py` com `GET /api/reviews/pending` (auth obrigatória via `X-API-Key`, isolamento `source IN ('pluggy', 'pluggy_projected')`, filtro de ciclo atual BRT dia 10 e faturas futuras, ordenação `date DESC, id DESC`, 17 categorias em ordem alfabética) e `POST /api/reviews/batch` (atômico com rollback integral, idempotente para reenvios idênticos, `404` para IDs ausentes ou `webhook`, `409 Conflict` em mutações conflitantes pós-revisão, gravação de `reviewed_at` em UTC e preservação imutável de `suggested_category`).
- **Shell web mobile-first unificado:** Criado `src/app/api/web_shell.py` zero-CDN em tema dark-slate (`DESIGN.md` + `EXPERIENCE.md`) sem qualquer menção a "Organizze", com barra fixa de abas (`Revisão` | `Limites`), desbloqueio inicial sem transações no SSR de `/revisao`, destaque verde + pill `Estorno` para valores negativos, pill de parcela e cartão, badge `Alterada`, toggle `Ignorar`/`Desfazer`, estado vazio `"Tudo revisado por hoje."`, validação inline em `/limites` (`Valor inválido em "<categoria>".`) e compartilhamento opcional da chave em `localStorage` (`"Lembrar neste aparelho"`).
- **Roteamento:** `src/app/main.py` passou a redirecionar `/` (`307`) para `/revisao`, montar `reviews.router` e remover menções ao Organizze nos metadados da app; `src/app/api/limits.py` delega `/limites` ao shell compartilhado preservando integralmente `GET/PUT /api/limits`.
- **Verificação:** Adicionados 6 testes abrangentes em `tests/api/test_reviews.py` — 44 testes passando (excluindo apenas o arquivo legado pré-existente `tests/services/test_intel_service.py`, escopo da Story 5.3).

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `WEBHOOK_API_KEY=test CALLMEBOT_USER=test PLUGGY_CLIENT_ID=test-cid PLUGGY_CLIENT_SECRET=test-secret PLUGGY_ITEM_ID_SANTANDER=item-santander PLUGGY_ITEM_ID_ITAU=item-itau .venv/bin/python -m pytest tests/ --ignore=tests/services/test_intel_service.py -v` -- expected: 44 passed, 0 failed.
