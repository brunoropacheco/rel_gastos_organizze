---
title: "Epic Technical Design — Consulta e Edição Retroativa de Transações (E06)"
template: arch-epic
version: 1.0.0
status: final
created: "2026-12-07"
updated: "2026-12-07"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-historico-transacoes/prd-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/ux-epic-historico-transacoes.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md
  - AGENTS.md
  - src/app/main.py
  - src/app/api/reviews.py
  - src/app/api/reports.py
  - src/app/api/limits.py
  - src/app/api/webhooks.py
  - src/app/api/web_shell.py
  - src/app/core/config.py
  - src/app/core/security.py
  - src/app/models/transaction.py
  - src/app/schemas/review.py
  - src/app/schemas/transaction.py
  - src/app/services/intel_service.py
  - src/app/services/sync_service.py
  - src/app/services/pluggy_categories.py
  - alembic/versions/9b7d2e4c1a80_pluggy_cutover_schema.py
---

# Epic Technical Design — Consulta e Edição Retroativa de Transações (E06)

## Table of Contents

- [Context and inherited spine](#context-and-inherited-spine) — documentos pais, metas numéricas, invariantes e escopo de E06
- [Codebase grounding](#codebase-grounding) — módulos vivos inspecionados, achados reais e impacto exato por arquivo
- [Story seam contracts](#story-seam-contracts) — arquitetura de módulos, rotas SSR/API, schemas Pydantic, queries SQL portáteis e telemetria
- [Data schema and migrations](#data-schema-and-migrations) — confirmação de zero migração Alembic, análise dos índices existentes e compatibilidade PostgreSQL + SQLite
- [Component and state flows](#component-and-state-flows) — sequência ponta a ponta, máquina de estados retroativa e auditoria de impacto em `sync_service.py` e `intel_service.py`
- [Invariants and decisions](#invariants-and-decisions) — decisões arquiteturais vinculantes (`AD-1` a `AD-7`) verificadas contra OKRs e invariantes
- [Security, telemetry and verification plan](#security-telemetry-and-verification-plan) — matriz de segurança, redação de segredos, eventos estruturados e suíte de testes
- [Spine impact and deferred](#spine-impact-and-deferred) — fronteira com o futuro `E07` (dias 9–10), impactos em docs/contexto e decisões delegadas ao `bmad-build`
- [Open questions](#open-questions) — fechamento de `E06-OQ-3` e itens estacionados fora do corte

## Context and inherited spine

- **Documentos de referência:** [Epic PRD — Consulta e Edição Retroativa de Transações](../prd-epic-historico-transacoes/prd-epic-historico-transacoes.md) (`v1.0.0`), [Epic UX Design (E06)](../ux-epic-historico-transacoes/ux-epic-historico-transacoes.md), [DESIGN.md (E06)](../ux-epic-historico-transacoes/DESIGN.md), [EXPERIENCE.md (E06)](../ux-epic-historico-transacoes/EXPERIENCE.md) e [Epic Technical Design — Migração Meu Pluggy (E05)](../arch-epic-migracao-meu-pluggy/arch-epic-migracao-meu-pluggy.md) (`v1.1.0`).
- **Apostas e escala:** Aplicação monolítica pessoal em container único no Railway (FastAPI + SQLModel + PostgreSQL + `cron`), sem multi-tenant, sem cache distribuído e sem bundler frontend separado (HTML5 + CSS/JS inline zero-CDN em `src/app/api/web_shell.py`).
- **Metas numéricas (OKRs) vinculantes do épico:**
  - **Agilidade de localização e correção no celular (`E06-KR-1`):** Passável `<= 60 s`, Bom `<= 20 s`, Excelente `<= 10 s` por correção (edição inline sem modal, mantendo filtros e scroll).
  - **Integridade pós-edição frente aos re-syncs do Pluggy (`E06-KR-2`):** `100%` preservadas sem sobrescrita (`0` regressões), `suggested_category` intacto e reflexo imediato no burn-rate/Telegram.
  - **Independência de SQL manual (`E06-KR-3`):** Passável `>= 80%`, Bom `>= 95%`, Excelente `100%` das correções feitas por `/transacoes`.
- **Invariantes vinculantes:** Sigilo de credenciais e SSR sem dados financeiros (`E06-INV-1`), Aritmética em centavos inteiros assinados sem `abs()` (`E06-INV-2`), Imutabilidade de `suggested_category` (`E06-INV-3`), Imutabilidade frente ao sync automático do Pluggy (`E06-INV-4`), Isolamento de escopo (`PLUGGY_SOURCES`, 2 cartões, 17 categorias fixas e preservação de `POST /api/reviews/batch` com `409 Conflict`, `E06-INV-5`).
- **Spine herdado de E05 e `AGENTS.md`:** Rotas FastAPI usam `Session` síncrono (`get_session` de `src/app/db/session.py`); `intel_service`, `report_service` e `run_cron.py` usam `AsyncSession` (`asyncpg`); proteção via `Depends(verify_webhook_api_key)` (`X-API-Key`); redação de segredos via `redact_secrets` + `extract_url_password`; docstrings em português; testes unitários em SQLite em memória (`pytest tests/`).
- **Fronteira explícita de escopo:** A visão dupla de fatura nos dias 9 e 10 (`E06-OQ-1`) pertence ao próximo épico **`E07`** e **não** entra neste design; o totalizador monetário agregado (`E06-OQ-2`) permanece explicitamente excluído da API e da UI de `/transacoes`.

## Codebase grounding

Inspeção direta dos módulos vivos no repositório que `E06-S1` e `E06-S2` criam, estendem ou integram:

| Área | Arquivo vivo inspecionado | Realidade atual e ajuste exato no E06 |
| --- | --- | --- |
| **App FastAPI** | [main.py](../../../src/app/main.py) | Registra `webhooks.router`, `limits.router`, `reviews.router` e `reports.router`. **Ação (`E06-S1`):** importar e registrar o novo router dedicado `transactions.router` (`src/app/api/transactions.py`), preservando `/` → `307 /revisao` e `/health`. |
| **Schemas de transação** | [transaction.py (schema)](../../../src/app/schemas/transaction.py), [webhooks.py](../../../src/app/api/webhooks.py) | **Achado importante:** `src/app/schemas/transaction.py` **já existe** e exporta `TransactionCreate` e `TransactionResponse` consumidos por `src/app/api/webhooks.py` e `tests/api/test_webhooks.py`. **Ação (`E06-S1`/`E06-S2`):** preservar integralmente os dois schemas existentes e adicionar no mesmo módulo `CardOption`, `ReviewedTransactionItem`, `TransactionListResponse`, `TransactionPatchRequest` e `TransactionPatchResponse`. |
| **Shell web mobile** | [web_shell.py](../../../src/app/api/web_shell.py) | Define `SHARED_STYLES`, `_render_nav(active_tab: Literal["revisao", "limites"])` (grid `1fr 1fr`), `render_revisao_html()` e `render_limits_html()`. Reutiliza `STORAGE_KEY = 'copiloto_api_key'`, `escapeHtml`, `formatBRL` e `formatShortDate` (ajuste `UTC-3`). **Ação (`E06-S1`/`E06-S2`):** evoluir `.top-nav` para `1fr 1fr 1fr`, promover `_render_nav` para `render_top_nav(active_tab: Literal["revisao", "transacoes", "limites"])` (mantendo `_render_nav = render_top_nav` por compatibilidade interna), adicionar os estilos delta de [DESIGN.md](../ux-epic-historico-transacoes/DESIGN.md) e criar `render_transacoes_html()` sem dados de transação no SSR e zero URLs externas. |
| **Fila `/revisao`** | [reviews.py](../../../src/app/api/reviews.py), [review.py (schema)](../../../src/app/schemas/review.py) | Usa `get_session`, `verify_webhook_api_key`, `get_current_cycle_month`, `_ensure_utc`, `PLUGGY_SOURCES`, `CARD_LABELS` e `FALLBACK_LIMITS`. `POST /api/reviews/batch` rejeita mutações conflitantes pós-revisão com `409 Conflict`. **Ação:** **nenhuma alteração funcional** em `reviews.py` (`E06-INV-5`). |
| **Modelo & Migrações** | [transaction.py (model)](../../../src/app/models/transaction.py), [9b7d2e4c1a80_pluggy_cutover_schema.py](../../../alembic/versions/9b7d2e4c1a80_pluggy_cutover_schema.py) | Head Alembic é `9b7d2e4c1a80`. Tabela `transactions` já contém todas as colunas (`review_status`, `invoice_date`, `card_key`, `category_name`, `suggested_category`, `is_projected`, `source`, `reviewed_at`, `installment`, `total_installments`, `amount_cents` assinado) e os índices `ix_transactions_review_invoice (review_status, invoice_date)`, `ix_transactions_review_status` e `ix_transactions_card_key`. **Ação:** **nenhuma migração Alembic** necessária (`AD-5`). |
| **Sync Meu Pluggy** | [sync_service.py](../../../src/app/services/sync_service.py) | `_sync_single_card` (linhas 538–588 e 659–665) já preserva `category_name`, `suggested_category`, `review_status` e `reviewed_at` em re-syncs de transações reais, em projeções existentes e na promoção in-place de parcelas Santander AA (auditoria detalhada em [Component and state flows](#component-and-state-flows)). Exporta `get_current_cycle_month()`, reutilizado pelo `GET /api/transactions`. **Ação:** **nenhuma alteração** em `sync_service.py`. |
| **Burn-Rate & Limites** | [intel_service.py](../../../src/app/services/intel_service.py), [reports.py](../../../src/app/api/reports.py) | `get_current_month_spent()` consulta diretamente `Transaction` sem cache, somando `amount_cents` assinados (sem `abs()`) apenas onde `source IN PLUGGY_SOURCES` e `review_status == "confirmada"`. `FALLBACK_LIMITS` define as 17 chaves fixas (todas lowercase). `reports.py` já aplica `redact_secrets` + `extract_url_password` em erros inesperados. **Ação:** **nenhuma alteração** em `intel_service.py` ou `reports.py`. |
| **Constantes Pluggy** | [pluggy_categories.py](../../../src/app/services/pluggy_categories.py) | Exporta `BRT`, `PLUGGY_SOURCES`, `REVIEW_STATUS_PENDING`, `REVIEW_STATUS_CONFIRMED`, `REVIEW_STATUS_IGNORED`, `CARD_KEY_SANTANDER`, `CARD_KEY_ITAU` e `CARD_LABELS`. **Ação:** reutilizar diretamente (opcionalmente adicionar `REVIEWED_STATUSES = (REVIEW_STATUS_CONFIRMED, REVIEW_STATUS_IGNORED)` em `pluggy_categories.py` ou em `transactions.py`). |
| **Autenticação** | [security.py](../../../src/app/core/security.py) | `APIKeyHeader(name="X-API-Key", auto_error=True)` retorna `403` se header ausente e `verify_webhook_api_key` levanta `401` se chave incorreta (`secrets.compare_digest`). **Ação:** aplicar `dependencies=[Depends(verify_webhook_api_key)]` nos dois endpoints de `/api/transactions*`. |

## Story seam contracts

Contratos compartilhados entre `E06-S1` (Navegação em 3 abas + SSR `/transacoes` + `GET /api/transactions`) e `E06-S2` (Edição retroativa `PATCH /api/transactions/{transaction_id}` + controles inline + telemetria + testes integrados com burn-rate e sync).

### 1. Arquitetura de módulos e rotas

```text
src/app/
├── main.py                      # registra transactions.router (novo)
├── api/
│   ├── transactions.py          # NOVO: GET /transacoes, GET /api/transactions, PATCH /api/transactions/{transaction_id}
│   ├── web_shell.py             # EVOLUÍDO: render_top_nav (3 abas) + render_transacoes_html() + estilos delta DESIGN.md
│   ├── reviews.py               # INTACTO (/revisao, GET /api/reviews/pending, POST /api/reviews/batch)
│   ├── limits.py                # INTACTO (/limites, GET/PUT /api/limits)
│   ├── reports.py               # INTACTO (POST /api/reports/telegram)
│   └── webhooks.py              # INTACTO (POST /api/webhooks/transactions)
└── schemas/
    └── transaction.py           # ESTENDIDO: mantém TransactionCreate/TransactionResponse + novos schemas E06
```

- **Sem nova camada de serviço artificial:** A consulta filtrada e a edição retroativa são operações CRUD transacionais diretas sobre `Transaction` em `Session` síncrono (exatamente no padrão de `src/app/api/reviews.py`), com helpers puros dentro de `src/app/api/transactions.py` (`_ensure_utc`, `_format_invoice_month`, `_serialize_reviewed_item`, `_parse_invoice_month`, `_resolve_default_invoice_month`). Não se cria `transaction_service.py` sem necessidade de reuso em outro consumidor.

### 2. Contrato SSR — `GET /transacoes` (`E06-S1`)

- **Handler:** `transacoes_page() -> HTMLResponse` em `src/app/api/transactions.py`.
- **Autenticação:** Página HTML pública (mesmo padrão de `/revisao` e `/limites`), porém **estritamente sem nenhum dado de transação, fatura ou valor financeiro embutido no HTML** (`E06-INV-1`).
- **Comportamento:**
  - Chama `render_transacoes_html()` em `src/app/api/web_shell.py`.
  - Renderiza `render_top_nav("transacoes")` com 3 abas em `1fr 1fr 1fr` na ordem exata: `Revisão` (`/revisao`, mantendo `#pending-badge`) → `Transações` (`/transacoes`, `aria-current="page"`) → `Limites` (`/limites`).
  - Zero URLs externas (`http://` / `https://`) e zero menções a `"Organizze"`.
  - No `init()` cliente, lê `localStorage.getItem('copiloto_api_key')`: se houver chave salva, dispara `GET /api/transactions` com header `X-API-Key`; se ausente (ou se a API responder `401`/`403`), exibe `.unlock-card` reutilizando `"Lembrar neste aparelho"`.
  - Sem `.sticky-footer` (conforme decisão UX em [ux-epic-historico-transacoes.md](../ux-epic-historico-transacoes/ux-epic-historico-transacoes.md)) e **sem totalizador monetário agregado** (`E06-OQ-2`).

### 3. Contrato HTTP — `GET /api/transactions` (`E06-S1`)

- **Auth obrigatória:** `dependencies=[Depends(verify_webhook_api_key)]` (`403` se header `X-API-Key` ausente; `401` se chave inválida).
- **Isolamento fixo (sempre aplicado):**
  - `Transaction.source.in_(PLUGGY_SOURCES)` (`("pluggy", "pluggy_projected")`)
  - `Transaction.review_status.in_(("confirmada", "ignorada"))`
  - Registros `source="webhook"` e transações `review_status="pendente"` **nunca** entram na listagem, na contagem `total_count`, em `available_invoices` nem em `has_any_reviewed`.
- **Ordenação determinística:** `Transaction.date.desc(), Transaction.id.desc()`.

#### Parâmetros de query

| Parâmetro | Tipo FastAPI | Padrão | Validação e regra de filtragem | Erro se inválido |
| --- | --- | --- | --- | --- |
| `q` | `Optional[str]` | `None` | Aplica `strip()`; se vazio, ignorado. Quando preenchido, filtra substring case-insensitive em `Transaction.description` (`func.lower(Transaction.description).contains(q.lower(), autoescape=True)`). | — |
| `category` | `Optional[str]` | `None` | Aplica `strip()`; se `None`, `""` ou `"all"`, não filtra. Caso contrário, deve pertencer exatamente a `FALLBACK_LIMITS` (17 chaves). | `422 Unprocessable Entity` |
| `invoice_month` | `Optional[str]` | `None` | Aplica `strip()`:<br>• Omitido ou `""`: aplica **padrão inteligente** — usa `get_current_cycle_month()` (BRT) se presente em `available_invoices`; senão `available_invoices[0]` (fatura mais recente com revisadas); senão `None` (sem filtro).<br>• `"all"`: sem filtro de fatura (`applied_invoice_month = None`), incluindo eventuais revisadas com `invoice_date IS NULL`.<br>• `YYYY-MM` (`^\d{4}-(0[1-9]|1[0-2])$` e `year > 1`): filtra `invoice_date IS NOT NULL` com `extract("year", invoice_date) == Y` e `extract("month", invoice_date) == M`. | `422 Unprocessable Entity` |
| `card_key` | `Optional[str]` | `None` | Aplica `strip()`; se `None`, `""` ou `"all"`, não filtra. Caso contrário, deve pertencer a `CARD_LABELS` (`"santander_aa"` ou `"itau_azul"`). | `422 Unprocessable Entity` |
| `review_status` | `Literal["all", "confirmada", "ignorada"]` | `"all"` | `"all"` mantém `("confirmada", "ignorada")`; `"confirmada"` ou `"ignorada"` restringe ao status exato. Rejeita `"pendente"` e qualquer outro valor. | `422 Unprocessable Entity` |
| `limit` | `int` (`Query(default=50, ge=1, le=200)`) | `50` | Quantidade máxima de itens retornados na página. | `422 Unprocessable Entity` |
| `offset` | `int` (`Query(default=0, ge=0)`) | `0` | Deslocamento para paginação incremental (`Carregar mais transações`). | `422 Unprocessable Entity` |

- **Regra para `Transaction.invoice_date IS NULL`:**
  - `available_invoices` considera **apenas** `invoice_date IS NOT NULL` (garantindo apenas strings `YYYY-MM` válidas).
  - Quando `applied_invoice_month` é um mês específico (`YYYY-MM`), a query inclui `Transaction.invoice_date.is_not(None)` junto de `extract("year", ...)` e `extract("month", ...)`, excluindo registros sem data de fatura daquele recorte mensal.
  - Quando `applied_invoice_month` é `None` (`invoice_month="all"` ou inexistência de faturas datadas), o predicado de `invoice_date` não é adicionado — eventuais transações revisadas sem `invoice_date` permanecem consultáveis e editáveis sob `"Todas as faturas"`, serializadas com `invoice_date: null` e `invoice_month: null`.

#### Exemplo de resposta `200 OK` (`TransactionListResponse`)

```json
{
  "status": "success",
  "total_count": 62,
  "has_more": true,
  "limit": 50,
  "offset": 0,
  "current_cycle_month": "2026-12",
  "applied_invoice_month": "2026-12",
  "available_invoices": ["2026-12", "2026-11"],
  "categories": [
    "alimentacao_casa",
    "anuidade",
    "assinaturas",
    "beleza",
    "casa",
    "compras",
    "delivery",
    "diversao-comida",
    "diversao-lazer",
    "educacao",
    "esporte",
    "marketing",
    "outros",
    "saude",
    "seguro_carro",
    "transp(ub+gas+vel+ccr)",
    "viagem"
  ],
  "cards": [
    {"key": "santander_aa", "label": "Santander AA"},
    {"key": "itau_azul", "label": "Itaú Azul"}
  ],
  "has_any_reviewed": true,
  "items": [
    {
      "id": 108,
      "date": "2026-12-06T14:32:00+00:00",
      "invoice_date": "2026-12-10T00:00:00+00:00",
      "invoice_month": "2026-12",
      "card_key": "santander_aa",
      "card_label": "Santander AA",
      "description": "AMAZON BR*PARCELADO",
      "amount_cents": 8990,
      "installment": 2,
      "total_installments": 6,
      "is_projected": true,
      "suggested_category": "compras",
      "category_name": "compras",
      "category_is_fallback": false,
      "review_status": "confirmada",
      "reviewed_at": "2026-12-06T22:15:10+00:00"
    }
  ]
}
```

- **Por que `current_cycle_month`, `applied_invoice_month`, `has_any_reviewed` e `category_is_fallback` fazem parte da resposta:**
  - `current_cycle_month`: evita reimplementar regra do dia 10 em BRT no JavaScript do browser para rotular `2026-12 (Ciclo atual)` no `<select>` de fatura ([EXPERIENCE.md](../ux-epic-historico-transacoes/EXPERIENCE.md)) e mantém o backend como fonte única de ciclo (seam limpo para o futuro `E07`).
  - `applied_invoice_month`: sincroniza exatamente o `<select>` de fatura no cliente com o padrão inteligente aplicado pelo servidor (e orienta o botão `Limpar filtros`).
  - `has_any_reviewed`: distingue com 100% de precisão o estado vazio global (`has_any_reviewed == false` → CTA `"Ir para Revisão"`) do estado vazio pós-filtro (`has_any_reviewed == true && total_count == 0` → CTA `"Limpar filtros"`).
  - `category_is_fallback`: sinaliza ao frontend quando um item `ignorada` não tinha `category_name` válido salvo no banco e recebeu fallback de serialização (`suggested_category` válido ou `"outros"`), habilitando a micro-pista `"Sugestão original: <categoria>"` especificada em [DESIGN.md](../ux-epic-historico-transacoes/DESIGN.md).
- **Ausência proposital de totalizador monetário:** Nenhum campo `total_cents`, `net_cents` ou soma agregada é incluído na resposta (`E06-OQ-2`).

### 4. Contrato HTTP — `PATCH /api/transactions/{transaction_id}` (`E06-S2`)

- **Auth obrigatória:** `dependencies=[Depends(verify_webhook_api_key)]` (`403` ausente / `401` inválida).
- **Path parameter:** `transaction_id: int = Path(..., ge=1)`.
- **Payload de entrada (`TransactionPatchRequest`):**
  ```json
  {
    "category_name": "alimentacao_casa",
    "review_status": "confirmada"
  }
  ```
  - Campos opcionais individualmente, porém **pelo menos um** (`category_name` ou `review_status`) é obrigatório.
  - `model_config = {"extra": "forbid"}`: qualquer tentativa de enviar campos estruturais ou imutáveis (`description`, `amount_cents`, `date`, `invoice_date`, `card_key`, `installment`, `total_installments`, `suggested_category`, `source`, etc.) falha imediatamente com `HTTP 422 Unprocessable Entity` (`E06-FR-05`).
  - `category_name` (quando enviado): deve pertencer exatamente a `FALLBACK_LIMITS` (`422` se inválido ou vazio).
  - `review_status` (quando enviado): `Literal["confirmada", "ignorada"]` (`422` para `"pendente"` ou qualquer outro valor).

#### Regras de domínio e matriz de status HTTP

| Ordem | Condição | Ação no banco | Resposta HTTP |
| --- | --- | --- | --- |
| 1 | Header `X-API-Key` ausente ou inválido | Nenhuma | `403` (ausente) / `401` (inválida) |
| 2 | `transaction_id < 1`, payload vazio, campo extra, categoria fora das 17 chaves ou `review_status` fora de `{"confirmada", "ignorada"}` | Nenhuma | `422 Unprocessable Entity` |
| 3 | Registro não encontrado por `id` **ou** `tx.source not in PLUGGY_SOURCES` (ex.: `source="webhook"`) | Nenhuma | `404 Not Found` (`"Transação não encontrada."`) |
| 4 | `tx.review_status == "pendente"` | Nenhuma | `409 Conflict` (`"Esta transação ainda está pendente. Revise-a na aba Revisão."`) |
| 5 | `target_status == "confirmada"` e `target_category` final (`payload.category_name` se fornecido, senão `tx.category_name`) é `None` ou fora de `FALLBACK_LIMITS` | Nenhuma | `422 Unprocessable Entity` (`"Informe uma categoria válida dentre as 17 chaves fixas para confirmar a transação."`) |
| 6 | **Idempotência (no-op):** `target_status == tx.review_status` **e** (`payload.category_name is None` ou `payload.category_name == tx.category_name`) | Nenhum `commit`, `reviewed_at` **não** sobrescrito, **sem** log `transaction_retroactive_edit` | `200 OK` com `{"status": "success", "changed": false, "item": {...}}` |
| 7 | **Mutação efetiva:** altera `review_status` e/ou `category_name` | Atualiza campos alterados + `tx.reviewed_at = datetime.now(timezone.utc)`; **nunca** altera `tx.suggested_category`; `commit()` + `refresh()`; emite log `transaction_retroactive_edit` | `200 OK` com `{"status": "success", "changed": true, "item": {...}}` |
| 8 | `SQLAlchemyError` durante persistência | `session.rollback()`; log de erro com `redact_secrets` + `extract_url_password` (sem stacktrace na resposta) | `500 Internal Server Error` (`"Erro ao salvar alteração da transação no banco de dados."`) |

#### Exemplo de resposta `200 OK` (`TransactionPatchResponse`)

```json
{
  "status": "success",
  "changed": true,
  "item": {
    "id": 108,
    "date": "2026-12-06T14:32:00+00:00",
    "invoice_date": "2026-12-10T00:00:00+00:00",
    "invoice_month": "2026-12",
    "card_key": "santander_aa",
    "card_label": "Santander AA",
    "description": "AMAZON BR*PARCELADO",
    "amount_cents": 8990,
    "installment": 2,
    "total_installments": 6,
    "is_projected": true,
    "suggested_category": "compras",
    "category_name": "alimentacao_casa",
    "category_is_fallback": false,
    "review_status": "confirmada",
    "reviewed_at": "2026-12-07T17:05:41+00:00"
  }
}
```

### 5. Schemas Pydantic canônicos (`src/app/schemas/transaction.py`)

Mantém intactos `TransactionCreate` e `TransactionResponse` (consumidos por `src/app/api/webhooks.py`) e adiciona:

```python
class CardOption(BaseModel):
    """Opção de cartão monitorado para o filtro da tela de transações."""

    key: str
    label: str


class ReviewedTransactionItem(BaseModel):
    """Representação serializada de uma transação Pluggy revisada (`confirmada` ou `ignorada`)."""

    id: int
    date: datetime
    invoice_date: Optional[datetime] = None
    invoice_month: Optional[str] = None
    card_key: str
    card_label: str
    description: str
    amount_cents: int
    installment: Optional[int] = None
    total_installments: Optional[int] = None
    is_projected: bool
    suggested_category: str
    category_name: str
    category_is_fallback: bool = False
    review_status: Literal["confirmada", "ignorada"]
    reviewed_at: Optional[datetime] = None


class TransactionListResponse(BaseModel):
    """Payload de resposta da consulta filtrada de transações revisadas (`GET /api/transactions`)."""

    status: Literal["success"] = "success"
    total_count: int
    has_more: bool
    limit: int
    offset: int
    current_cycle_month: str
    applied_invoice_month: Optional[str] = None
    available_invoices: list[str]
    categories: list[str]
    cards: list[CardOption]
    has_any_reviewed: bool
    items: list[ReviewedTransactionItem]


class TransactionPatchRequest(BaseModel):
    """Payload de edição retroativa de categoria e/ou status (`PATCH /api/transactions/{id}`)."""

    model_config = {"extra": "forbid"}

    category_name: Optional[str] = Field(
        default=None,
        description="Nova categoria dentre as 17 chaves fixas de FALLBACK_LIMITS",
    )
    review_status: Optional[Literal["confirmada", "ignorada"]] = Field(
        default=None,
        description="Novo status revisado ('confirmada' ou 'ignorada')",
    )

    @model_validator(mode="after")
    def validate_patch_fields(self) -> "TransactionPatchRequest":
        """
        Valida que pelo menos um campo mutável foi informado e que `category_name`,
        quando presente, pertence às 17 chaves exatas de `FALLBACK_LIMITS`.

        Args:
            Nenhum.

        Returns:
            A própria instância validada de `TransactionPatchRequest`.

        Raises:
            ValueError: Quando nenhum campo é informado ou a categoria é inválida.
        """
        if self.category_name is None and self.review_status is None:
            raise ValueError("Informe ao menos 'category_name' ou 'review_status'.")
        if self.category_name is not None and self.category_name not in FALLBACK_LIMITS:
            raise ValueError(f"Categoria inválida: {self.category_name!r}")
        return self


class TransactionPatchResponse(BaseModel):
    """Payload de resposta após edição retroativa (`PATCH /api/transactions/{id}`)."""

    status: Literal["success"] = "success"
    changed: bool
    item: ReviewedTransactionItem
```

### 6. Queries SQL portáteis (PostgreSQL + SQLite)

Todas as consultas usam SQLAlchemy/SQLModel core compatível com PostgreSQL (`psycopg2`) e SQLite em memória (sem `to_char`, sem `strftime` cru, sem `ILIKE` específico de dialeto):

```python
REVIEWED_STATUSES: tuple[str, str] = (REVIEW_STATUS_CONFIRMED, REVIEW_STATUS_IGNORED)

# 1. Existência global de revisadas (O(1) via ix_transactions_review_status)
has_any_reviewed = (
    session.exec(
        select(Transaction.id)
        .where(
            Transaction.source.in_(PLUGGY_SOURCES),
            Transaction.review_status.in_(REVIEWED_STATUSES),
        )
        .limit(1)
    ).first()
    is not None
)

# 2. Faturas distintas disponíveis ordenadas DESC (somente invoice_date IS NOT NULL)
year_expr = extract("year", Transaction.invoice_date)
month_expr = extract("month", Transaction.invoice_date)
invoice_rows = session.exec(
    select(year_expr, month_expr)
    .where(
        Transaction.source.in_(PLUGGY_SOURCES),
        Transaction.review_status.in_(REVIEWED_STATUSES),
        Transaction.invoice_date.is_not(None),
    )
    .distinct()
    .order_by(year_expr.desc(), month_expr.desc())
).all()
available_invoices = [
    f"{int(y):04d}-{int(m):02d}"
    for y, m in invoice_rows
    if y is not None and m is not None
]

# 3. Filtros combináveis (AND)
conditions = [
    Transaction.source.in_(PLUGGY_SOURCES),
    Transaction.review_status.in_(
        REVIEWED_STATUSES if review_status == "all" else (review_status,)
    ),
]
if applied_invoice_month is not None:
    target_year = int(applied_invoice_month[:4])
    target_month = int(applied_invoice_month[5:7])
    conditions.extend(
        [
            Transaction.invoice_date.is_not(None),
            extract("year", Transaction.invoice_date) == target_year,
            extract("month", Transaction.invoice_date) == target_month,
        ]
    )
if card_key_clean:
    conditions.append(Transaction.card_key == card_key_clean)
if category_clean:
    conditions.append(Transaction.category_name == category_clean)
if q_clean:
    conditions.append(
        func.lower(Transaction.description).contains(q_clean.lower(), autoescape=True)
    )

# 4. Contagem exata e página ordenada determinística
total_count = int(
    session.exec(select(func.count()).select_from(Transaction).where(*conditions)).one()
)
rows = session.exec(
    select(Transaction)
    .where(*conditions)
    .order_by(Transaction.date.desc(), Transaction.id.desc())
    .offset(offset)
    .limit(limit)
).all()
```

### 7. Contrato de telemetria estruturada (`E06-M1`, `E06-M2`)

- **`E06-M1` — Evento `transaction_retroactive_edit` (em `src/app/api/transactions.py`, nível `INFO`, somente quando `changed == True` após `commit()`):**
  ```text
  transaction_retroactive_edit tx_id=<int> card_key=<santander_aa|itau_azul> invoice_month=<YYYY-MM|none> old_status=<confirmada|ignorada> new_status=<confirmada|ignorada> category_changed=<true|false> old_category=<cat|none> new_category=<cat|none> is_projected=<true|false>
  ```
  - **Restrição absoluta (`E06-INV-1`):** Nunca incluir `description`, `amount_cents`, `X-API-Key` ou qualquer segredo da aplicação.
- **`E06-M2` — Auditoria pós-edição e re-sync:** Mantida sem tabela auxiliar — cruzamento direto entre `transactions.reviewed_at`, `suggested_category`, `category_name`, `review_status` no PostgreSQL e os logs `pluggy_sync_summary` (`E05-M1`) / `cycle_reconciliation` (`E05-M3`).

## Data schema and migrations

### Análise de schema e índices existentes

A revisão Alembic atual (`9b7d2e4c1a80_pluggy_cutover_schema.py`) já materializa integralmente o modelo necessário em `transactions`:

| Índice existente em `transactions` | Colunas | Papel nas consultas de E06 |
| --- | --- | --- |
| `transactions_pkey` | `(id)` | Lookup `O(log n)` em `PATCH /api/transactions/{transaction_id}` e desempate determinístico `id DESC`. |
| `ix_transactions_review_invoice` | `(review_status, invoice_date)` | Atende diretamente o filtro padrão de `GET /api/transactions` (`review_status IN ('confirmada', 'ignorada')` + competência de fatura) e a agregação `DISTINCT` de `available_invoices`. |
| `ix_transactions_review_status` | `(review_status)` | Atende `has_any_reviewed` (`LIMIT 1`) e filtro por status sob `"Todas as faturas"`. |
| `ix_transactions_card_key` | `(card_key)` | Atende combinações com filtro de cartão (`santander_aa` / `itau_azul`). |
| `ix_transactions_external_id` / `projection_key` / `hash_signature` | `(external_id)`, `(projection_key)`, `(hash_signature)` | Garantem deduplicação e promoção in-place no `sync_service.py` sem conflito com edições retroativas. |

### Decisão: zero migração Alembic no E06 (`AD-5`)

- **Nenhuma coluna nova** é necessária: `category_name`, `suggested_category`, `review_status`, `reviewed_at`, `invoice_date`, `card_key`, `is_projected`, `installment`, `total_installments`, `source`, `amount_cents` e `description` já existem com tipos e nullability adequados.
- **Nenhum índice novo** se justifica no volume real: trata-se de base pessoal com ~50–150 transações/mês (~600–1.800 linhas/ano). Após aplicar `review_status` e `invoice_date` (ou `card_key`), o filtro `func.lower(description).contains(..., autoescape=True)` varre dezenas de linhas em `< 1 ms` no PostgreSQL sem necessidade de extensão `pg_trgm` / índice GIN (que introduziria divergência de DDL frente aos testes em SQLite).
- **Zero risco de downtime ou rollback de schema:** O deploy de `E06` é puramente aditivo na camada de aplicação (rotas FastAPI + shell HTML), totalmente reversível por rollback de imagem sem tocar no banco.

### Notas de compatibilidade PostgreSQL + SQLite

1. **`extract("year" / "month", Transaction.invoice_date)`:** Retorna `Decimal` no PostgreSQL e `int` no SQLite; sempre converter com `int(y)` e `int(m)` antes de formatar `f"{int(y):04d}-{int(m):02d}"`.
2. **Datetimes naive em SQLite:** SQLite descarta `tzinfo` ao persistir `DateTime`; usar `_ensure_utc()` (mesmo padrão de `src/app/api/reviews.py`) em `date`, `invoice_date` e `reviewed_at` na serialização para garantir ISO-8601 com `+00:00` consistente nos dois bancos.
3. **Busca `func.lower(...).contains(..., autoescape=True)`:** Escapa `%`, `_` e `\` de forma portável em PostgreSQL e SQLite. Limitação conhecida: `lower()` nativo do SQLite é ASCII-only para caracteres acentuados, enquanto o PostgreSQL respeita locale UTF-8; na prática, descrições de cartão retornadas pelo Meu Pluggy são majoritariamente ASCII maiúsculas (`UBER *TRIP`, `IFOOD *PEDIDO`, `CARREFOUR BAIRRO`), mantendo paridade operacional plena.
4. **Sessão síncrona:** `src/app/api/transactions.py` usa `Session = Depends(get_session)` (`psycopg2` em produção, SQLite `StaticPool` nos testes) seguindo exatamente `AGENTS.md` e `src/app/api/reviews.py`, sem misturar `AsyncSession`.

## Component and state flows

### 1. Fluxo ponta a ponta — consulta, edição retroativa, burn-rate e re-sync

```mermaid
sequenceDiagram
    participant Bruno as Bruno (Celular)
    participant Web as /transacoes (web_shell.py)
    participant API as transactions.py (/api/transactions*)
    participant DB as PostgreSQL (Railway)
    participant Sync as sync_service.py (:30 e 07h/22h)
    participant Intel as intel_service.py / reports.py

    Bruno->>Web: Toca na aba "Transações" (/transacoes)
    Web-->>Bruno: HTML SSR limpo (3 abas, zero transações embutidas)
    Web->>API: GET /api/transactions (X-API-Key, sem invoice_month)
    API->>DB: has_any_reviewed + DISTINCT YYYY-MM (DESC)
    API->>API: Resolve padrão inteligente (get_current_cycle_month BRT -> mais recente -> None)
    API->>DB: COUNT + SELECT filtrado (PLUGGY_SOURCES, confirmada/ignorada, date DESC, id DESC)
    DB-->>API: Itens + metadados
    API-->>Web: 200 OK (TransactionListResponse sem totalizador monetário)
    Web-->>Bruno: Renderiza filtros + cards (Confirmada / Ignorada / Projetada / Estorno)

    Bruno->>Web: Troca categoria ou toca em Ignorar / Restaurar (card travado em Salvando...)
    Web->>API: PATCH /api/transactions/{id} (X-API-Key, category_name/review_status)
    API->>DB: Busca por id; valida PLUGGY_SOURCES (404) e != pendente (409)
    alt Sem mudança efetiva (idempotente)
        API-->>Web: 200 OK (changed=false, reviewed_at preservado, sem log)
    else Mutação efetiva
        API->>DB: Atualiza category_name/review_status + reviewed_at UTC (suggested_category intacto)
        DB-->>API: Commit atômico
        API->>API: Log INFO transaction_retroactive_edit (sem descrição/valor/segredos)
        API-->>Web: 200 OK (changed=true, item atualizado)
    end
    Web-->>Bruno: Atualiza card in-place (ou remove se sair do filtro ativo) + banner verde

    Note over Sync,DB: Varreduras futuras do Meu Pluggy (:30 e 07h/22h BRT)
    Sync->>DB: Upsert por external_id / projection_key / promoção in-place
    Note over Sync,DB: Preserva 100% category_name, suggested_category, review_status e reviewed_at

    Note over Intel,DB: Próximo ciclo 07h/22h BRT ou POST /api/reports/telegram
    Intel->>DB: SELECT confirmadas do ciclo atual BRT (centavos assinados sem abs())
    Intel-->>Bruno: Relatório Telegram refletindo imediatamente a edição retroativa
```

### 2. Máquina de estados de revisão com edição retroativa

```mermaid
stateDiagram-v2
    [*] --> pendente: Ingestão Pluggy / projeção Santander sem anterior confirmada
    pendente --> confirmada: POST /api/reviews/batch (confirm + categoria das 17)
    pendente --> ignorada: POST /api/reviews/batch (ignore)

    confirmada --> confirmada: PATCH /api/transactions/{id} (nova categoria das 17; atualiza reviewed_at)
    confirmada --> ignorada: PATCH /api/transactions/{id} (review_status=ignorada; sai do burn-rate)
    ignorada --> confirmada: PATCH /api/transactions/{id} (review_status=confirmada + categoria válida; entra no burn-rate)
    ignorada --> ignorada: PATCH /api/transactions/{id} (nova categoria das 17; mantém ignorada)

    note right of pendente
        PATCH /api/transactions/{id} -> 409 Conflict
        (exclusiva da fila /revisao)
    end note

    note right of confirmada
        POST /api/reviews/batch conflitante -> 409 Conflict
        Re-sync Pluggy e promoção in-place -> preservam decisão
        suggested_category -> SEMPRE IMUTÁVEL
    end note
```

### 3. Auditoria de impacto em `sync_service.py` e `intel_service.py` (código real verificado)

A inspeção linha a linha de [sync_service.py](../../../src/app/services/sync_service.py) e [intel_service.py](../../../src/app/services/intel_service.py) confirmou que **ambos os motores já são compatíveis com edições retroativas sem alteração de código**, conforme os 6 cenários auditados abaixo:

| Cenário auditado | Evidência no código vivo | Comportamento após edição retroativa em `/transacoes` | Risco / Ação |
| --- | --- | --- | --- |
| **1. Re-sync de transação real (`external_id` existente)** | `sync_service.py` L538–L555 | Atualiza apenas metadados operacionais (`invoice_date`, `date`, `amount_cents`, `description`, `installment`, `total_installments`, `pluggy_category`, `card_key`). **Nunca** toca em `category_name`, `suggested_category`, `review_status` ou `reviewed_at`. | **Zero risco (blindado).** |
| **2. Re-sync de parcela projetada Santander AA ainda aberta (`projection_key` existente)** | `sync_service.py` L660–L664 | Busca `Transaction.projection_key == projection_key` independentemente de `review_status` (`confirmada` ou `ignorada`) e executa `continue`. Não sobrescreve a edição nem duplica a parcela. | **Zero risco (blindado).** |
| **3. Promoção in-place de parcela projetada Santander AA no fechamento da fatura** | `sync_service.py` L382–L396 (`_find_matching_projection`) e L558–L588 | `_find_matching_projection` busca por `(is_projected=True, card_key, installment, total_installments, mesmo mês, merchant_key)` **sem filtrar `review_status`**. Promove tanto projeções `confirmada` quanto `ignorada`, atualizando `external_id`, `hash_signature`, `source="pluggy"`, `is_projected=False`, `projection_key=None` e preservando integralmente `category_name`, `suggested_category`, `review_status` e `reviewed_at`. | **Zero risco (blindado).** |
| **4. Herança para a próxima parcela Santander `N+1/T` quando `N/T` foi editada *antes* da projeção** | `sync_service.py` L399–L446 (`_find_previous_confirmed_installment`) e L693–L705 | • Se Bruno recategorizou `N/T` (mantendo `confirmada`), `N+1/T` herda automaticamente a nova `category_name`.<br>• Se Bruno ignorou `N/T` (`confirmada → ignorada`), `_find_previous_confirmed_installment` retorna `None` e `N+1/T` nasce `pendente` em `/revisao` (seguro: não entra no burn-rate sem confirmação explícita). | **Comportamento desejável e seguro.** |
| **5. Edição de `N/T` *depois* que `N+1/T` já foi projetada** | `sync_service.py` L660–L664 | Como `N+1/T` já existe por `projection_key`, o sync não a altera retroativamente. Cada parcela já criada preserva sua própria decisão revisada (`E06-INV-4`); caso queira ajustar `N+1/T` também, Bruno edita `N+1/T` em `/transacoes`. | **Intencional e alinhado a `E06-INV-4`.** |
| **6. Faturas passadas fechadas (`bill_month < current_cycle_month`) e reflexo em `intel_service.py`** | `sync_service.py` L498–L501; `intel_service.py` L209–L252 | Faturas de ciclos passados são ignoradas pelo sync (`skipped_historical`), dando proteção dupla ao histórico. Para o ciclo atual, `get_current_month_spent()` lê diretamente `Transaction` do PostgreSQL em tempo real (sem cache), filtrando `review_status == "confirmada"` e somando `amount_cents` assinados (sem `abs()`), logo toda alteração de categoria ou `confirmada ↔ ignorada` (inclusive em estornos `< 0`) reflete no próximo cálculo (07h/22h BRT e `POST /api/reports/telegram`). | **Zero risco (verificado).** |

### 4. Controle de concorrência e consistência na UI (`/transacoes`)

- **Leitura (`GET /api/transactions`):** O script inline mantém contador monotônico `requestSeq` (a cada mudança de filtro/busca com debounce `300ms` ou `Enter`, incrementa `requestSeq`; respostas de requisições antigas são descartadas ao chegar fora de ordem). Paginação `"Carregar mais transações"` usa trava `isLoadingMore` contra duplo clique.
- **Mutação (`PATCH /api/transactions/{id}`):** Um conjunto `savingIds = new Set()` trava **apenas o card em edição** (`disabled` no `<select>` e botões, rótulo `"Salvando..."`), permitindo leitura dos demais cards. Em qualquer falha (`401`/`403`, `404`, `409`, `422`, `500` ou erro de rede), o card reverte imediatamente para `tx.persisted_category` / `tx.persisted_status` e exibe o banner vermelho correspondente de [EXPERIENCE.md](../ux-epic-historico-transacoes/EXPERIENCE.md).
- **Saída do filtro ativo pós-mutação:** Se o item atualizado deixar de satisfazer o filtro de categoria ou status atualmente selecionado na tela, o frontend remove o card da lista visível, decrementa `total_count` exibido na `.results-bar` e informa no `#feedback` com sufixo `"(oculta pelo filtro atual)."` sem resetar o scroll nem recarregar a página inteira.

## Invariants and decisions

### AD-1 — Router dedicado `src/app/api/transactions.py` e extensão não-destrutiva de `src/app/schemas/transaction.py`
- **Binds:** `src/app/api/transactions.py` (`E06-S1`, `E06-S2`), `src/app/schemas/transaction.py` (`E06-S1`, `E06-S2`) e `src/app/main.py` (`E06-S1`).
- **Prevents:** Inchaço de `src/app/api/reviews.py` (que permanece dedicado exclusivamente à fila `pendente`), quebra do contrato legado de `webhooks.py` (`TransactionCreate`/`TransactionResponse`) ou criação de camadas de abstração desnecessárias.
- **Rule:** Isolar `GET /transacoes`, `GET /api/transactions` e `PATCH /api/transactions/{transaction_id}` no novo router `transactions.router` registrado em `main.py`, usando `Session` síncrono (`get_session`) e mantendo `reviews.py` e `POST /api/reviews/batch` (`409 Conflict`) intocados. Estender `src/app/schemas/transaction.py` preservando intactos os schemas existentes de webhook.
- **Why:** Sustenta `E06-INV-5`, espelha o padrão modular de `reviews.py`/`limits.py`/`reports.py` e mantém o código enxuto e fácil de testar.

### AD-2 — Evolução do shell mobile-first para 3 abas e SSR sem dados financeiros em `/transacoes`
- **Binds:** `src/app/api/web_shell.py` (`E06-S1`, `E06-S2`) e `src/app/api/transactions.py` (`E06-S1`).
- **Prevents:** Vazamento de dados financeiros no HTML público, quebra de layout em `360px`–`430px`, inconsistência visual entre abas ou introdução de dependências/CDNs externos.
- **Rule:** Evoluir `.top-nav` para 3 colunas iguais (`1fr 1fr 1fr`) via `render_top_nav(active_tab: Literal["revisao", "transacoes", "limites"])` (ordem `Revisão` | `Transações` | `Limites`, preservando `#pending-badge` apenas em `Revisão` e alias `_render_nav`), adicionar `render_transacoes_html()` sem nenhuma transação/fatura embutida no SSR, reutilizar `copiloto_api_key` em `localStorage`, manter zero URLs externas/zero `"Organizze"` e omitir `.sticky-footer` e qualquer totalizador monetário agregado (`E06-OQ-2`).
- **Why:** Cumpre integralmente `E06-FR-01`, `E06-INV-1`, `E06-KR-1` (`<= 20 s` no celular) e os contratos de [DESIGN.md](../ux-epic-historico-transacoes/DESIGN.md) e [EXPERIENCE.md](../ux-epic-historico-transacoes/EXPERIENCE.md).

### AD-3 — Padrão inteligente de fatura, filtros combináveis `AND`, isolamento estrito e paginação `limit`/`offset`
- **Binds:** `GET /api/transactions` em `src/app/api/transactions.py` (`E06-S1`) e UI de filtros em `web_shell.py` (`E06-S1`).
- **Prevents:** Tela vazia enganosa na virada do ciclo (dia 11), exposição de itens `pendente` ou `source="webhook"`, payloads pesados no celular ao consultar `"Todas as faturas"` ou divergência de timezone entre servidor e browser.
- **Rule:** Filtrar sempre `source IN PLUGGY_SOURCES` e `review_status IN ("confirmada", "ignorada")`, ordenando por `date DESC, id DESC`. Quando `invoice_month` for omitido, resolver no backend: `get_current_cycle_month()` (BRT) se presente em `available_invoices`, senão `available_invoices[0]`, senão `None`; devolver `current_cycle_month`, `applied_invoice_month`, `available_invoices` (`DESC`) e `has_any_reviewed` para sincronizar a UI sem lógica duplicada. Rejeitar `category`, `card_key`, `invoice_month` ou `review_status` inválidos (incluindo `"pendente"`) com `422`. Adotar paginação simples `limit` (padrão `50`, máx. `200`) + `offset` (padrão `0`) com `total_count` e `has_more`, fechando `E06-OQ-3`. Registros com `invoice_date IS NULL` ficam fora de filtros mensais `YYYY-MM` e de `available_invoices`, mas permanecem acessíveis sob `invoice_month="all"`.
- **Why:** Atende `E06-FR-02`, `E06-FR-03`, `E06-FR-04` e `E06-KR-1` com simplicidade e sem totalizador monetário fora de escopo.

### AD-4 — Contrato restrito, idempotente e imutável de edição retroativa (`PATCH /api/transactions/{transaction_id}`)
- **Binds:** `PATCH /api/transactions/{transaction_id}` em `src/app/api/transactions.py` e `TransactionPatchRequest` em `src/app/schemas/transaction.py` (`E06-S2`).
- **Prevents:** Alteração de campos estruturais/valores, corrupção da métrica de acurácia (`suggested_category`), bypass da fila `/revisao` em itens `pendente`, restauração de transação sem categoria válida ou poluição de `reviewed_at`/logs em reenvios idênticos.
- **Rule:** Aceitar apenas `category_name` (17 chaves de `FALLBACK_LIMITS`) e/ou `review_status` (`"confirmada"` | `"ignorada"`) com `extra="forbid"` e pelo menos um campo obrigatório (`422` fora disso). Retornar `404` se ID inexistente ou fora de `PLUGGY_SOURCES`; `409` se `review_status == "pendente"`; `422` se tentativa de confirmar/restaurar resultar em categoria final nula ou inválida. Em no-op (`changed == False`), responder `200 OK` sem alterar `reviewed_at`, sem `commit` e sem emitir log. Em mutação efetiva (`changed == True`), atualizar `reviewed_at` em UTC preservando `suggested_category` imutável e emitir log seguro `transaction_retroactive_edit` (`E06-M1`).
- **Why:** Garante `E06-FR-05`, `E06-FR-06`, `E06-INV-2`, `E06-INV-3`, `E06-INV-4` e `E06-KR-2`/`E06-KR-3`.

### AD-5 — Zero migração Alembic e portabilidade total de SQL (PostgreSQL + SQLite)
- **Binds:** `src/app/api/transactions.py` (`E06-S1`, `E06-S2`) e `tests/api/test_transactions.py` (`E06-S1`, `E06-S2`).
- **Prevents:** Migrações de schema desnecessárias em produção, divergência entre suíte de testes em SQLite e execução real em PostgreSQL, ou falhas com wildcards `LIKE` (`%`, `_`).
- **Rule:** Não criar nova revisão Alembic — reutilizar integralmente o schema `9b7d2e4c1a80` e seus índices (`ix_transactions_review_invoice`, `ix_transactions_review_status`, `ix_transactions_card_key`). Escrever todas as queries usando exclusivamente primitivas portáteis SQLAlchemy (`extract("year"/"month", ...)`, `func.lower(...).contains(..., autoescape=True)`, `func.count()`) e normalizar datetimes na serialização via `_ensure_utc()`.
- **Why:** Mantém deploy de risco mínimo, suíte de testes rápida em SQLite em memória e latência sub-milissegundo no volume pessoal do PostgreSQL.

### AD-6 — Imutabilidade frente ao sync Pluggy e consistência imediata com burn-rate/Telegram
- **Binds:** Integração de `transactions.py` com `sync_service.py` e `intel_service.py` (`E06-S2`).
- **Prevents:** Regressão silenciosa de categoria/status após varreduras horárias (`:30`) ou diárias (`07h/22h BRT`), duplicação de parcelas projetadas Santander ou distorção de sinal em estornos.
- **Rule:** Manter `sync_service.py` e `intel_service.py` sem alterações estruturais, comprovando via testes integrados que: (a) re-sync de transação real e promoção in-place de parcela projetada Santander preservam categoria/status editados em `/transacoes`; (b) `intel_service.calculate_burn_rate_velocity()` reflete imediatamente reclassificações e alternâncias `confirmada ↔ ignorada`, preservando centavos inteiros assinados (inclusive estornos negativos `< 0`).
- **Why:** Sustenta `E06-FR-07`, `E06-INV-2`, `E06-INV-4` e `E06-KR-2`.

### AD-7 — Autenticação `X-API-Key`, sanitização de erros e telemetria sem dados sensíveis
- **Binds:** `src/app/api/transactions.py` (`E06-S1`, `E06-S2`) e `src/app/api/web_shell.py` (`E06-S1`, `E06-S2`).
- **Prevents:** Acesso não autorizado a histórico financeiro, vazamento de credenciais/senhas em logs ou respostas `500`, ou exposição de descrições/valores individuais nos logs do Railway.
- **Rule:** Proteger `GET /api/transactions` e `PATCH /api/transactions/{transaction_id}` com `Depends(verify_webhook_api_key)`. Tratar `SQLAlchemyError` com `session.rollback()`, sanitizar mensagens de erro em log com `redact_secrets(..., (settings.pluggy_client_secret, settings.webhook_api_key, settings.callmebot_user, extract_url_password(settings.database_url)))` e devolver mensagem genérica ao cliente (`HTTP 500`). Restringir o log `transaction_retroactive_edit` estritamente a metadados estruturais (`tx_id`, `card_key`, `invoice_month`, `old_status`, `new_status`, `category_changed`, `old_category`, `new_category`, `is_projected`).
- **Why:** Cumpre `E06-FR-08`, `E06-INV-1`, `E06-M1` e política de segurança de `AGENTS.md`.

## Security, telemetry and verification plan

### Matriz de segurança

| Superfície | Proteção aplicada | Verificação obrigatória |
| --- | --- | --- |
| `GET /transacoes` | SSR estático sem dados financeiros, zero URLs externas, chave em `<input type="password">` + `localStorage` | Teste verifica ausência de descrições/valores do banco no HTML retornado mesmo com registros revisados no DB. |
| `GET /api/transactions` | `Depends(verify_webhook_api_key)` (`403` sem header, `401` chave errada) + escopo travado em `PLUGGY_SOURCES` e revisadas | Testes de `403`/`401` + teste garantindo que `source="webhook"` e `review_status="pendente"` nunca aparecem. |
| `PATCH /api/transactions/{id}` | `Depends(verify_webhook_api_key)` + `extra="forbid"` + validação de 17 categorias + isolamento `404`/`409` + rollback + `redact_secrets` | Testes de `401`/`403`/`404`/`409`/`422`/`500` + teste simulando `SQLAlchemyError` contendo segredo na exceção validando `[REDACTED]` no log e ausência na resposta HTTP. |
| Log `transaction_retroactive_edit` | Apenas metadados estruturais (sem `description`, sem `amount_cents`, sem segredos) | Teste capturando `caplog` valida presença de todas as chaves esperadas e ausência de `description`, valor e `webhook_api_key`. |

### Plano de verificação automatizada (`pytest tests/`)

Novo arquivo de testes **`tests/api/test_transactions.py`** (seguindo exatamente a fixture SQLite em memória + `StaticPool` + `get_session` override de [test_reviews.py](../../../tests/api/test_reviews.py)), além de atualização dos testes de navegação compartilhada quando aplicável:

1. **Testes da fatia `E06-S1` (SSR, 3 abas, auth, filtros, ordenação e paginação):**
   - `GET /transacoes` retorna `200 text/html`, zero `"organizze"`, zero `http://`/`https://`, zero dados de transação embutidos no SSR, renderiza 3 abas (`/revisao`, `/transacoes`, `/limites`) com `aria-current="page"` em `Transações`, `font-size: 16px`, `min-height: 44px`, `copiloto_api_key` e ausência de totalizador monetário.
   - `GET /revisao` e `GET /limites` passam a exibir a 3ª aba `href="/transacoes"` mantendo todos os testes existentes de `test_reviews.py` e `test_limits.py` verdes.
   - `GET /api/transactions` sem `X-API-Key` → `403`; com chave errada → `401`.
   - Isolamento: retorna apenas `source in ("pluggy", "pluggy_projected")` com `review_status in ("confirmada", "ignorada")`; exclui `pendente` e `source="webhook"` da lista, de `total_count`, de `available_invoices` e de `has_any_reviewed`.
   - Padrão inteligente de fatura: (a) ciclo atual BRT tem revisadas → aplica ciclo atual; (b) ciclo atual só tem pendentes e mês anterior tem revisadas → aplica mês anterior mais recente; (c) banco sem revisadas → `has_any_reviewed=False`, `available_invoices=[]`, `applied_invoice_month=None`.
   - Filtros combináveis `AND`: busca textual case-insensitive `q` (incluindo espaços nas bordas e caracteres `%`/`_`), `category`, `invoice_month` (`YYYY-MM` e `"all"`), `card_key` (`santander_aa`, `itau_azul`) e `review_status` (`all`, `confirmada`, `ignorada`).
   - Comportamento de `invoice_date IS NULL`: excluído quando `invoice_month=YYYY-MM`, incluído quando `invoice_month="all"` (`invoice_month: null`), excluído de `available_invoices`.
   - Validações `422`: `category` desconhecida, `card_key` desconhecido, `invoice_month` malformado (`2026-13`, `abc`, `2026-1`), `review_status="pendente"`, `limit=0`, `limit=201`, `offset=-1`.
   - Ordenação determinística `date DESC, id DESC` + paginação `limit`/`offset` validando `total_count` e `has_more`.
   - Serialização de item `ignorada` sem `category_name` válido devolvendo fallback (`suggested_category` válido ou `"outros"`) com `category_is_fallback=True`.

2. **Testes da fatia `E06-S2` (PATCH retroativo, invariantes, integração burn-rate e sync):**
   - `PATCH /api/transactions/{id}`: auth (`403`/`401`), `404` para ID inexistente e para `source="webhook"`, `409` para `review_status="pendente"`, `422` para payload vazio, campo extra (`amount_cents`, `description`, `suggested_category`), categoria fora das 17 chaves e `review_status="pendente"`.
   - Troca de categoria em item `confirmada` e em item `ignorada`: atualiza `category_name` e `reviewed_at` UTC, mantém `suggested_category` inalterado, retorna `changed=True`.
   - Alternância `confirmada → ignorada` e `ignorada → confirmada` (incluindo restauração com categoria explícita e erro `422` ao tentar restaurar item ignorado com `category_name=None` sem enviar categoria válida).
   - Idempotência: reenvio com mesmos `category_name` e `review_status` retorna `200 OK` com `changed=False`, preserva `reviewed_at` original e **não** emite log `transaction_retroactive_edit`.
   - Telemetria `E06-M1`: captura `caplog` em mutação efetiva confirmando `transaction_retroactive_edit` com todos os campos estruturais e garantindo ausência de `description`, valor e segredos.
   - Falha de banco (`SQLAlchemyError`): executa `rollback()`, retorna `500`, mantém estado anterior intacto e redige segredos no log (`[REDACTED]`).
   - **Teste integrado com `intel_service.calculate_burn_rate_velocity`:** valida reflexo imediato após (a) troca de categoria de compra, (b) `confirmada → ignorada`, (c) `ignorada → confirmada`, e (d) reclassificação/descarte de estorno negativo (`amount_cents < 0`) preservando soma assinada sem `abs()`.
   - **Teste integrado com `sync_service._sync_single_card`:** valida que após editar categoria/status em `/transacoes` (tanto em transação real quanto em parcela projetada `is_projected=True` do Santander AA), novo re-sync e promoção in-place no fechamento preservam `100%` da `category_name`, `review_status`, `reviewed_at` e `suggested_category`.
   - Regressão: rodar toda a suíte existente (`WEBHOOK_API_KEY=test CALLMEBOT_USER=test PLUGGY_CLIENT_ID=test PLUGGY_CLIENT_SECRET=test PLUGGY_ITEM_ID_SANTANDER=test PLUGGY_ITEM_ID_ITAU=test pytest tests/`) confirmando zero regressões em `/revisao`, `/limites`, `/api/reports/telegram`, `sync_service` e `intel_service`.

## Spine impact and deferred

### Fronteira com o futuro Épico `E07` (visão dupla nos dias 9 e 10)
- `GET /api/transactions` reutiliza diretamente `get_current_cycle_month()` de [sync_service.py](../../../src/app/services/sync_service.py) como ponto único de verdade da competência padrão em BRT, e expõe `current_cycle_month` + `available_invoices` na resposta.
- Nenhuma lógica de visão dupla de faturas (dias 9 e 10) entra em `E06`; quando `E07` for desenhado, poderá evoluir a seleção de competência a partir dessa fronteira limpa sem quebrar o contrato de `GET /api/transactions` nem `PATCH /api/transactions/{transaction_id}`.

### Impactos em documentos pais e contexto do repositório
- **[AGENTS.md](../../../AGENTS.md):** Após o merge de `E06-S1` e `E06-S2`, atualizar a lista de rotas para incluir `/transacoes`, `GET /api/transactions` e `PATCH /api/transactions/{transaction_id}` (protegidos por `verify_webhook_api_key`, sem SSR de dados financeiros) e registrar a distinção entre imutabilidade frente ao sync automático do Pluggy e edição retroativa manual em `/transacoes`.
- **PRD pai (`prd-v1.md`) e Iniciativa (`initiative-rel-gastos-organizze.md`):** Sincronização recomendada conforme seção *Changes to the parent* do [Epic PRD E06](../prd-epic-historico-transacoes/prd-epic-historico-transacoes.md).

### Decisões delegadas ao `bmad-build` (nível de implementação)
- Organização interna dos helpers de validação/serialização em `src/app/api/transactions.py` (ex.: compartilhar `_ensure_utc` via helper leve ou manter local sem acoplamento cíclico entre routers).
- Estrutura exata de eventos DOM no script inline de `render_transacoes_html()` em `src/app/api/web_shell.py`, respeitando todos os IDs/classes/tokens de [DESIGN.md](../ux-epic-historico-transacoes/DESIGN.md) e a tabela de microcopy exata de [EXPERIENCE.md](../ux-epic-historico-transacoes/EXPERIENCE.md).
- Eventual extração de `REVIEWED_STATUSES = (REVIEW_STATUS_CONFIRMED, REVIEW_STATUS_IGNORED)` em `src/app/services/pluggy_categories.py` para reuso limpo.

## Open questions

- **Resolvida neste design (`E06-OQ-3` — Paginação vs. rolagem incremental):** Fechada em `AD-3` com paginação simples `limit=50` (máx. `200`), `offset=0`, `total_count` e `has_more` acoplados ao botão `"Carregar mais transações"` definido em [EXPERIENCE.md](../ux-epic-historico-transacoes/EXPERIENCE.md).
- **Estacionada fora de escopo (`E06-OQ-1` → futuro `E07`):** Visão dupla de fatura nos dias 9 e 10 (compras do dia 9 em diante entrando na fatura seguinte antes da virada do dia 11). Não bloqueia nenhuma entrega de `E06`.
- **Resolvida pós-teste real (`E06-OQ-2` — Totalizador dinâmico filtrado):** Adotada em `2026-12-10` após feedback do Bruno: `TransactionListResponse` inclui `total_amount_cents: int` (soma SQL `COALESCE(SUM(amount_cents), 0)` sobre todo o recorte filtrado sem paginação, preservando centavos assinados sem `abs()`; soma apenas `confirmada` quando `review_status="all"` ou `"confirmada"`, e soma `ignorada` quando `review_status="ignorada"`), exibida na barra `.filtered-total-bar` de `/transacoes` com ajuste assinado imediato após `PATCH`.
