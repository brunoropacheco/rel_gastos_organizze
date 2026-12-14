---
title: "Epic Technical Design — Migração Organizze para Meu Pluggy (E05)"
template: arch-epic
version: 1.1.0
status: final
created: "2026-12-04"
updated: "2026-12-06"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md
  - pyproject.toml
  - Dockerfile
  - entrypoint.sh
  - src/app/main.py
  - src/app/core/config.py
  - src/app/core/security.py
  - src/app/core/utils.py
  - src/app/db/session.py
  - src/app/models/transaction.py
  - src/app/models/limit.py
  - src/app/schemas/limit.py
  - src/app/schemas/organizze.py
  - src/app/api/limits.py
  - src/app/api/reports.py
  - src/app/api/web_shell.py
  - src/app/api/webhooks.py
  - src/app/services/sync_service.py
  - src/app/services/intel_service.py
  - src/app/services/notify_service.py
  - src/app/services/report_service.py
  - src/scripts/run_cron.py
  - scripts/spike_pluggy.py
  - scripts/pluggy_proxima_fatura.py
  - alembic/versions/29545e8cab1a_initial_schema.py
  - alembic/versions/c26ac59bcc6d_add_installments.py
  - alembic/versions/3916e00b6a2b_add_category_name_to_transactions.py
  - alembic/versions/fdae2e16f39a_add_credit_card_id.py
  - alembic/versions/46b307df2197_add_invoice_date.py
---

# Epic Technical Design — Migração Organizze para Meu Pluggy (E05)

## Table of Contents

- [Context and inherited spine](#context-and-inherited-spine) — documentos pais, metas numéricas, invariantes e premissas herdadas
- [Codebase grounding](#codebase-grounding) — módulos vivos, migrações, armadilhas reais e limpeza de código legado
- [Story seam contracts](#story-seam-contracts) — contratos HTTP, DTOs, variáveis de ambiente, de-para estático e telemetria entre stories
- [Data schema and migrations](#data-schema-and-migrations) — evolução da tabela `transactions`, diagrama ER, índices, corte limpo e rollback
- [Component and state flows](#component-and-state-flows) — sequência horária silenciosa (`:30`), ciclo completo 2x/dia, relatório sob demanda, regras por banco, projeção/promoção de parcelas e falhas
- [Invariants and decisions](#invariants-and-decisions) — decisões vinculantes (`AD-1` a `AD-7`) verificadas contra OKRs e invariantes
- [Spine impact and deferred](#spine-impact-and-deferred) — impactos na arquitetura pai, UX e itens delegados ao `bmad-build`
- [Open questions](#open-questions) — pendências operacionais não bloqueantes

## Context and inherited spine

- **Documentos de referência:** [Epic PRD — Migração Organizze para Meu Pluggy](../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md), [Experience Spine](../ux-epic-migracao-meu-pluggy/EXPERIENCE.md), [Design Tokens](../ux-epic-migracao-meu-pluggy/DESIGN.md), [Prototype Plan Meu Pluggy](../prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md) e [Arquitetura da Iniciativa](../architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md).
- **Apostas e escala:** Sistema pessoal de uso exclusivo do Bruno em container único no Railway (FastAPI + PostgreSQL + `cron`), sem multi-tenant, sem mensageria externa e sem bundler/SPA separado.
- **Metas numéricas (OKRs) vinculantes do épico:**
  - **Precisão da fatura vs. banco (`E05-KR-1`):** Passável `<= R$ 50,00`, Bom `<= R$ 1,00`, Excelente `R$ 0,00`.
  - **Confiabilidade da varredura 2x/dia (`E05-KR-2`):** Passável `>= 90%`, Bom `>= 98%`, Excelente `100%` (14/14 ciclos completos semanais às 07h e 22h BRT com sync + envio Telegram `pluggy_sync_summary ... telegram=ok`, acompanhados da saúde das varreduras horárias silenciosas `hourly_sync_run` em `E05-M1`).
  - **Acerto do de-para inicial (`E05-KR-3`):** Passável `>= 50%`, Bom `>= 70%`, Excelente `>= 85%` confirmadas sem troca.
- **Invariantes vinculantes:** Sigilo de credenciais (`E05-INV-1`), Aritmética em centavos inteiros com sinal (`E05-INV-2`), Gate de revisão (`E05-INV-3`), Imutabilidade pós-revisão (`E05-INV-4`), Escopo exclusivo dos 2 cartões e 17 categorias (`E05-INV-5`).
- **Spine herdado:** A arquitetura pai ([architecture-rel-gastos-organizze.md](../architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md)) não numera `AD-n`; portanto as decisões deste épico iniciam em `AD-1`. Padrões ratificados do repositório: FastAPI + SQLModel + Alembic sobre PostgreSQL (`ssl=require`), `X-API-Key` via `WEBHOOK_API_KEY`, docstrings em português, dinheiro em centavos inteiros e testes unitários em SQLite em memória (`pytest tests/`).

## Codebase grounding

Inspeção direta dos módulos vivos no repositório que `E05-S1`, `E05-S2` e `E05-S3` alteram ou removem:

| Área | Arquivo vivo inspecionado | Realidade atual e ajuste necessário |
| --- | --- | --- |
| **Config & Auth** | [config.py](../../../src/app/core/config.py), [security.py](../../../src/app/core/security.py) | `Settings()` é instanciado no import exigindo `token_organizze`. Trocar por credenciais Pluggy; reutilizar `verify_webhook_api_key` (`X-API-Key` + `secrets.compare_digest`). |
| **Sessões DB** | [session.py](../../../src/app/db/session.py), [run_cron.py](../../../src/scripts/run_cron.py) | Rotas FastAPI e `sync_service` usam `Session` síncrono (`psycopg2`); `intel_service` e `run_cron` usam `AsyncSession` (`asyncpg`). Preservar a separação atual. |
| **Modelo `Transaction`** | [transaction.py](../../../src/app/models/transaction.py), [46b307df2197_add_invoice_date.py](../../../alembic/versions/46b307df2197_add_invoice_date.py) | Cabeça do Alembic é `46b307df2197`. `amount_cents` tem `Field(ge=0)` apenas em Python (sem `CHECK` no Postgres) — remover `ge=0` para aceitar estornos negativos. `hash_signature` é `UNIQUE NOT NULL`. |
| **Limites & HTML** | [limit.py](../../../src/app/models/limit.py), [limit.py (schema)](../../../src/app/schemas/limit.py), [limits.py](../../../src/app/api/limits.py), [web_shell.py](../../../src/app/api/web_shell.py) | `FALLBACK_LIMITS` define as 17 chaves exatas. Shell compartilhado em `web_shell.py` (HTML5 + CSS/JS inline zero-CDN, sem `"Organizze"`) serve `/revisao` e `/limites` preservando `GET/PUT /api/limits`; em `/revisao`, expõe o botão `"Gerar relatório no Telegram"` (`POST /api/reports/telegram` com trava contra duplo clique) e estado vazio informando a próxima sincronização horária. |
| **Relatório sob demanda** | [reports.py](../../../src/app/api/reports.py), [report_service.py](../../../src/app/services/report_service.py), [main.py](../../../src/app/main.py) | Router `reports.router` registrado em `main.py` expõe `POST /api/reports/telegram` protegido por `verify_webhook_api_key` (`X-API-Key`) e `asyncio.Lock` (`_report_lock`, `409 Conflict` em concorrência), delegando a `report_service.build_and_send_burn_rate_report()` com respostas `200`/`502`/`500` e redação de segredos em logs. |
| **Sync & Remoção Organizze** | [sync_service.py](../../../src/app/services/sync_service.py), [organizze.py (schema)](../../../src/app/schemas/organizze.py), [spike_pluggy.py](../../../scripts/spike_pluggy.py), [pluggy_proxima_fatura.py](../../../scripts/pluggy_proxima_fatura.py) | Remover `src/app/services/organizze.py`, `src/app/schemas/organizze.py`, `tests/services/test_organizze.py`, `test_organizze_api.py`, `scripts/spike_pluggy.py` e `scripts/pluggy_proxima_fatura.py` em `E05-S1`. |
| **Burn-rate & Telegram** | [intel_service.py](../../../src/app/services/intel_service.py), [notify_service.py](../../../src/app/services/notify_service.py), [report_service.py](../../../src/app/services/report_service.py) | **Armadilhas reais corrigidas:** (1) `intel_service.py` sem `abs()` no total/categoria e com data de referência em BRT (`UTC-3`, evitando virada às 22h BRT do dia 10); (2) `notify_service.py` com `max(0.0, c_spent / c_limit)` na barra de categoria em saldo negativo de estorno. `report_service.py` centraliza `build_async_db_url()` (compartilhada com `run_cron.py`) e `build_and_send_burn_rate_report()` (reaproveitando `calculate_burn_rate_velocity`, `format_telegram_message` e `send_telegram_message`). |
| **Webhook estacionado** | [webhooks.py](../../../src/app/api/webhooks.py) | Rota mantida sem alteração destrutiva, mas registros `source="webhook"` ficam isolados da fila de revisão e do cálculo de burn-rate. |
| **Cron & Container** | [Dockerfile](../../../Dockerfile), [entrypoint.sh](../../../entrypoint.sh), [run_cron.py](../../../src/scripts/run_cron.py) | Três entradas de crontab em UTC: `0 10 * * *` (07h BRT, `run_jobs()`), `0 1 * * *` (22h BRT, `run_jobs()`) e `30 * * * * --sync-only` (sincronização horária silenciosa via `run_hourly_sync()`, sem burn-rate e sem Telegram). Manter `env >> /etc/environment` em `entrypoint.sh`. |

## Story seam contracts

Contratos compartilhados entre `E05-S1` (Ingestão Pluggy), `E05-S2` (Web Mobile de Revisão e Limites) e `E05-S3` (Burn-Rate, Telegram e Cron). Nenhum cliente externo ou épico irmão consome estes endpoints internos, portanto os contratos vivem canonicamente nesta seção (sem `contract.yaml` separado).

### 1. Contrato de variáveis de ambiente (`src/app/core/config.py`)

| Variável | Obrigatória | Padrão | Uso / Story |
| --- | --- | --- | --- |
| `DATABASE_URL` | Sim (prod) | `postgresql://...` | PostgreSQL Railway (`S1`, `S2`, `S3`) |
| `WEBHOOK_API_KEY` | Sim | — | Auth `X-API-Key` para `/api/reviews/*`, `PUT /api/limits`, `POST /api/reports/telegram` e `/api/webhooks/transactions` (`S2` / PR #31) |
| `CALLMEBOT_USER` | Sim | — | Envio Telegram CallMeBot (`S3`) |
| `PLUGGY_CLIENT_ID` | Sim | — | Auth `POST /auth` na API Meu Pluggy (`S1`) |
| `PLUGGY_CLIENT_SECRET` | Sim | — | Auth `POST /auth` — **nunca logar** (`S1`, `E05-INV-1`) |
| `PLUGGY_ITEM_ID_SANTANDER` | Sim | — | `itemId` da conexão Santander AA (`S1`) |
| `PLUGGY_ITEM_ID_ITAU` | Sim | — | `itemId` da conexão Itaú Azul (`S1`) |
| `PLUGGY_ACCOUNT_ID_SANTANDER` | Não | `None` | Override explícito do `accountId` Santander AA (`S1`) |
| `PLUGGY_ACCOUNT_ID_ITAU` | Não | `None` | Override explícito do `accountId` Itaú Azul (`S1`) |
| `PLUGGY_API_BASE_URL` | Não | `https://api.pluggy.ai` | Base URL da API Meu Pluggy (`S1`) |
| ~~`TOKEN_ORGANIZZE`~~ | Removida | — | Excluída de `Settings` e de Railway no cutover (`E05-FR-01`) |

### 2. Contrato de domínio compartilhado (constantes e enums)

- **Origens válidas no pipeline Pluggy:** `PLUGGY_SOURCES = ("pluggy", "pluggy_projected")`.
- **Status de revisão (`review_status`):** `"pendente"` | `"confirmada"` | `"ignorada"`.
- **Cartões monitorados (`card_key` → rótulo UI/log):**
  - `"santander_aa"` → `"Santander AA"` (final `7444`, projeção de parcelas ativa)
  - `"itau_azul"` → `"Itaú Azul"` (final `0185`, alocação por `billForecastDate`, sem projeção)
- **Categorias válidas:** estritamente as 17 chaves de `FALLBACK_LIMITS` em [intel_service.py](../../../src/app/services/intel_service.py#L14-L32).
- **Fuso de referência do ciclo (dia 10):** `BRT = timezone(timedelta(hours=-3))` (sem dependência de pacote `tzdata` no container `python:3.12-slim`).

### 3. Contrato do de-para estático puro (`E05-FR-06`)

Mapeamento determinístico exclusivamente sobre `pluggy_category.strip().lower()` — **sem regras por descrição e sem aprendizado automático** (decisão confirmada pelo Bruno). Qualquer categoria ausente, nula ou não listada retorna `"outros"`.

| Chaves Pluggy (lowercase) | Categoria destino (17 fixas) |
| --- | --- |
| `groceries`, `supermarkets`, `bakery` | `alimentacao_casa` |
| `credit card fees`, `bank fees`, `late payment and overdraft costs` | `anuidade` |
| `digital services`, `telecommunications`, `streaming`, `subscriptions`, `software` | `assinaturas` |
| `personal care`, `beauty`, `cosmetics` | `beleza` |
| `housing`, `home improvement`, `houseware`, `furniture`, `utilities`, `electricity`, `water`, `internet` | `casa` |
| `shopping`, `clothing`, `electronics`, `department stores`, `online shopping`, `retail`, `pet supplies and vet` | `compras` |
| `food delivery` | `delivery` |
| `eating out`, `restaurants`, `cafes`, `coffee shops`, `bars`, `bars and nightlife`, `fast food` | `diversao-comida` |
| `entertainment`, `cinema`, `cinema, theater and concerts`, `events`, `hobbies`, `games`, `leisure`, `gambling` | `diversao-lazer` |
| `education`, `books`, `bookstores`, `courses`, `tuition` | `educacao` |
| `sports`, `sports goods`, `gym`, `gyms and fitness centers`, `fitness` | `esporte` |
| `marketing`, `advertising` | `marketing` |
| `healthcare`, `pharmacy`, `hospital`, `hospital clinics and labs`, `doctor`, `dentist`, `health insurance` | `saude` |
| `auto insurance`, `car insurance`, `vehicle insurance`, `insurance` | `seguro_carro` |
| `taxi and ride-hailing`, `public transit`, `public transportation`, `gas stations`, `fuel`, `parking`, `tolls`, `tolls and in vehicle payment`, `transportation`, `automotive` | `transp(ub+gas+vel+ccr)` |
| `airport and airlines`, `hotels`, `lodging`, `travel`, `car rental` | `viagem` |
| Qualquer outra categoria, `None` ou vazia (`taxes`, `iof`, `transfers`, `credit`, etc.) | `outros` |

### 4. Contrato HTTP da interface web, API de revisão e relatório sob demanda (`E05-S2` / PR #31)

- **Rotas HTML (shell dark-slate compartilhado em `src/app/api/web_shell.py`, `DESIGN.md` + `EXPERIENCE.md`, zero URLs externas, sem menções a "Organizze"):**
  - `GET /` → redirect `307` para `/revisao`.
  - `GET /revisao` → HTML da aba `Revisão` ativa; **não embute transações no HTML** (privacidade); ao carregar, se houver chave salva em `localStorage` (`"Lembrar neste aparelho"`), dispara `GET /api/reviews/pending` automaticamente; caso contrário, solicita a chave de acesso para destravar a fila. Expõe o botão **"Gerar relatório no Telegram"** (dispara `POST /api/reports/telegram` com guarda contra duplo clique `isSendingReport` + `reportBtn.disabled = true` enquanto em voo) e estado vazio informando que novos gastos aparecem após a próxima sincronização horária.
  - `GET /limites` → HTML da aba `Limites` ativa com a mesma barra de abas fixa e seção de chave compartilhada; preserva compatibilidade integral com `GET /api/limits` e `PUT /api/limits`.

- **`GET /api/reviews/pending`** *(Auth obrigatória: `X-API-Key` via `verify_webhook_api_key` — `401`/`403` se ausente ou inválida)*
  - **Filtro:** `source IN ('pluggy', 'pluggy_projected')` AND `review_status == 'pendente'` AND `(year(invoice_date), month(invoice_date)) >= (ano_ciclo_atual_BRT, mes_ciclo_atual_BRT)` (comparação por ano/mês compatível com PostgreSQL e SQLite).
  - **Ordenação:** `date DESC, id DESC`.
  - **Resposta `200 OK`:**
    ```json
    {
      "status": "success",
      "pending_count": 2,
      "categories": ["alimentacao_casa", "anuidade", "... (17 chaves exatas em ordem alfabética)"],
      "items": [
        {
          "id": 42,
          "date": "2026-12-03T18:20:00+00:00",
          "invoice_date": "2026-12-10T00:00:00+00:00",
          "card_key": "santander_aa",
          "card_label": "Santander AA",
          "description": "BOOKING.COM",
          "amount_cents": -149000,
          "installment": null,
          "total_installments": null,
          "is_projected": false,
          "suggested_category": "viagem",
          "category_name": "viagem"
        }
      ]
    }
    ```

- **`POST /api/reviews/batch`** *(Auth obrigatória: `X-API-Key` via `verify_webhook_api_key` — `401`/`403` se ausente ou inválida)*
  - **Payload de entrada:**
    ```json
    {
      "decisions": [
        {"id": 42, "action": "confirm", "category_name": "viagem"},
        {"id": 43, "action": "ignore"}
      ]
    }
    ```
  - **Validação (`422 Unprocessable Entity`):** `decisions` não vazia; sem `id`s duplicados no mesmo lote; `action` em `{"confirm", "ignore"}`; `category_name` obrigatório e pertencente a `FALLBACK_LIMITS` quando `action == "confirm"`.
  - **Semântica transacional e idempotente:** executa em transação única (`commit` ou `rollback` integral). Se algum `id` não existir ou não pertencer a `PLUGGY_SOURCES`, retorna `404` sem gravar parcialmente. Reenvios idênticos para itens já `confirmada` (mesma `category_name`) ou já `ignorada` são aceitos de forma idempotente (no-op sem erro); tentativas conflitantes sobre item já revisado retornam `409 Conflict` sem sobrescrever (`E05-INV-4`). Nunca altera `suggested_category`; grava `reviewed_at = datetime.now(timezone.utc)`.
  - **Resposta `200 OK`:**
    ```json
    {
      "status": "success",
      "processed": 2,
      "confirmed": 1,
      "ignored": 1,
      "changed_category": 0,
      "remaining_pending": 0
    }
    ```

- **`POST /api/reports/telegram`** *(`src/app/api/reports.py`, registrado em `src/app/main.py`; Auth obrigatória: `X-API-Key` via `Depends(verify_webhook_api_key)` — `401`/`403` se ausente ou inválida)*
  - **Controle de concorrência:** `asyncio.Lock` em processo único (`_report_lock`). Se `_report_lock.locked()` no início da requisição (ex.: duplo clique ou múltiplas abas), retorna imediatamente **`409 Conflict`** (`"Já existe um envio de relatório em andamento. Aguarde alguns segundos."`).
  - **Execução:** dentro de `async with _report_lock`, delega para `report_service.build_and_send_burn_rate_report()`, que reutiliza `build_async_db_url()`, `calculate_burn_rate_velocity()` (centavos inteiros, somente transações `confirmada`, ciclo dia 10 em BRT), `format_telegram_message()` e `send_telegram_message()`.
  - **Respostas:**
    - **`200 OK` (`TelegramReportResponse`):** `{"status": "success", "message": "Relatório enviado ao Telegram."}`.
    - **`502 Bad Gateway`:** quando `send_telegram_message()` retorna `False` (`"Não foi possível enviar o relatório ao Telegram. Tente novamente."`), sem expor credenciais.
    - **`500 Internal Server Error`:** em exceção inesperada, aplica `redact_secrets` (sobre `pluggy_client_secret`, `webhook_api_key`, `callmebot_user` e senha da `database_url` via `extract_url_password`) no log e devolve mensagem genérica ao cliente (`"Erro ao calcular o relatório. Tente novamente."`), garantindo zero vazamento de credenciais (`E05-INV-1`).

### 5. Contrato de telemetria estruturada (`E05-M1`, `E05-M2`, `E05-M3`)

- **`E05-M1` — Ciclo completo 07h/22h BRT (em `sync_service.py` / `run_cron.py`, log INFO/ERROR por ciclo):** `pluggy_sync_summary status=<ok|partial|error> cards=<n> inserted_pending=<n> projected_confirmed=<n> projected_pending=<n> reconciled=<n> skipped_payments=<n> skipped_phantoms=<n> skipped_historical=<n> telegram=<ok|error>` (zero valores individuais e zero credenciais).
- **`E05-M1` — Varredura horária silenciosa `:30` (em `run_cron.py` via `run_hourly_sync()`, log INFO em `ok` / ERROR caso contrário):** `hourly_sync_run pluggy_sync_summary status=<ok|partial|error> cards=<n> inserted_pending=<n> projected_confirmed=<n> projected_pending=<n> reconciled=<n> skipped_payments=<n> skipped_phantoms=<n> skipped_historical=<n>` (apenas contagens, **sem** campo `telegram=`, e segredos redigidos via `redact_secrets` em logs de erro).
- **`E05-M2` (em Postgres, consultável após 7 dias):** colunas `suggested_category`, `category_name`, `review_status` e `reviewed_at` em `transactions` (`SUM(CASE WHEN category_name = suggested_category THEN 1 ELSE 0 END) / COUNT(*)` sobre `review_status = 'confirmada' AND is_projected = false`).
- **`E05-M3` (em `intel_service.py` / `run_cron.py`, log INFO por ciclo — nunca no texto do Telegram):** `cycle_reconciliation cycle=<YYYY-MM> santander_confirmed_cents=<int> santander_projected_cents=<int> itau_confirmed_cents=<int> pending_count=<int> pending_cents=<int>`.

## Data schema and migrations

```mermaid
erDiagram
    LIMITS {
        int id PK
        string category UK "17 chaves fixas"
        int limit_cents "centavos >= 0"
    }

    TRANSACTIONS {
        int id PK
        string description "max 255"
        int amount_cents "centavos com sinal (+ compra, - estorno)"
        datetime date "UTC aware"
        datetime invoice_date "UTC aware (YYYY-MM-10)"
        string hash_signature UK "pluggy:<uuid> | proj:<sha256> | webhook:<sha256>"
        string external_id UK "UUID Pluggy (NULL se projetada/webhook)"
        string projection_key UK "santander_aa|prev_tx_id|N+1/T|YYYY-MM (NULL apos promocao)"
        string card_key "santander_aa | itau_azul"
        int credit_card_id "legado nullable"
        int installment "parcela atual"
        int total_installments "total de parcelas"
        string pluggy_category "categoria bruta em ingles"
        string suggested_category "de-para inicial imutavel (E05-M2)"
        string category_name "categoria final confirmada (17 chaves)"
        string review_status "pendente | confirmada | ignorada"
        bool is_projected "true somente para projecao Santander"
        string source "pluggy | pluggy_projected | webhook"
        datetime reviewed_at "UTC quando revisada pelo Bruno"
        datetime created_at "UTC"
    }

    LIMITS ||--o{ TRANSACTIONS : "category == category_name (logico)"
```

### Alterações no modelo `Transaction` (`src/app/models/transaction.py`)

- **Remoção de restrição em Python:** trocar `amount_cents: int = Field(ge=0)` por `amount_cents: int` (sem `ge=0`, permitindo estornos negativos conforme `E05-INV-2`).
- **Novas colunas adicionadas via Alembic** (revisão filha de `46b307df2197`):
  - `external_id`: `VARCHAR(128)`, nullable, índice `UNIQUE` (`ix_transactions_external_id`).
  - `projection_key`: `VARCHAR(255)`, nullable, índice `UNIQUE` (`ix_transactions_projection_key`).
  - `card_key`: `VARCHAR(32)`, nullable, índice (`ix_transactions_card_key`).
  - `pluggy_category`: `VARCHAR(100)`, nullable.
  - `suggested_category`: `VARCHAR(100)`, nullable.
  - `review_status`: `VARCHAR(20)`, `NOT NULL`, `server_default="pendente"`, índice (`ix_transactions_review_status`).
  - `is_projected`: `BOOLEAN`, `NOT NULL`, `server_default=sa.false()`.
  - `reviewed_at`: `TIMESTAMP`, nullable.
- **Índice composto para leitura de burn-rate e fila:** `ix_transactions_review_invoice` em `(review_status, invoice_date)`.
- **Tabela `Limits`:** inalterada (todos os limites configurados pelo Bruno são preservados integralmente).

### Sequência de migração e segurança de rollback

1. **Corte limpo de dados legados (decisão do Bruno):** o `upgrade()` executa `DELETE FROM transactions` antes de criar os novos índices únicos, eliminando registros históricos do Organizze e webhooks antigos da tabela `transactions` (o histórico legado já está preservado localmente no arquivo Excel fora do Git).
2. **Adição de colunas e índices:** executada na mesma transação DDL do PostgreSQL. Como o app executa `alembic upgrade head` no boot (`CMD` do `Dockerfile`) e no início do `run_cron.py`, a migração é idempotente e executa uma única vez.
3. **Rollback (`downgrade()`):** remove os índices e as 8 colunas novas, restaurando exatamente o schema da revisão `46b307df2197`. **Limitação explícita de rollback:** a limpeza das linhas legadas (`DELETE FROM transactions`) não é revertida pelo `downgrade()`; caso o histórico Organizze seja necessário no futuro, a fonte de recuperação é a planilha `.xls` mantida fora do repositório.

## Component and state flows

### Fluxos agendados (horário `:30` e ciclos 07h/22h BRT), relatório sob demanda e resiliência

```mermaid
sequenceDiagram
    participant Cron as Cron (UTC)
    participant Run as run_cron.py
    participant Sync as sync_service.py
    participant Pluggy as pluggy_client.py → api.pluggy.ai
    participant DB as PostgreSQL
    participant Intel as intel_service.py
    participant TG as notify_service.py → CallMeBot

    Note over Cron,DB: (a) Varredura horária silenciosa — 30 * * * * (--sync-only)
    Cron->>Run: main(["--sync-only"]) → run_hourly_sync()
    Run->>Sync: run_sync_and_reconcile(sync_session, emit_summary_log=False)
    Sync->>Pluggy: POST /auth + /accounts + /bills + /v2/transactions (cursor)
    alt Falha de auth, rede ou exceção
        Pluggy-->>Sync: PluggySyncError (segredos redigidos)
        Sync-->>Run: summary(status=error|partial), DB preservado
        Run-->>Cron: Log hourly_sync_run pluggy_sync_summary (sem telegram=) + exit 1 se error
    else Sync OK
        Sync->>DB: Descarta pagamentos/fantasmas, upsert external_id, projeção Santander
        Sync-->>Run: summary(status=ok)
        Run-->>Cron: Log hourly_sync_run pluggy_sync_summary (sem burn-rate, sem Telegram) + exit 0
    end

    Note over Cron,TG: (b) Ciclo completo agendado — 07h BRT (0 10 * * *) e 22h BRT (0 1 * * *)
    Cron->>Run: main([]) → run_jobs()
    Run->>DB: alembic upgrade head
    Run->>Sync: run_sync_and_reconcile(sync_session, emit_summary_log=False)
    Sync->>Pluggy: POST /auth (clientId, clientSecret)
    alt Falha de auth ou rede no Pluggy
        Pluggy-->>Sync: PluggySyncError (segredos redigidos)
        Sync-->>Run: summary(status=error), DB intocado
    else Auth OK
        loop Para cada cartao (santander_aa, itau_azul)
            Sync->>Pluggy: GET /accounts?itemId&type=CREDIT
            Sync->>Pluggy: GET /bills?accountId + GET /v2/transactions (cursor)
            alt Falha neste cartao
                Pluggy-->>Sync: PluggySyncError
                Sync->>DB: rollback do cartao + log sanitizado
            else Dados recebidos
                Sync->>Sync: Descarta pagamentos/fantasmas + recorte ciclo atual e futuras
                Sync->>DB: Upsert por external_id (preserva confirmada/ignorada)
                Sync->>DB: Santander: promove projecoes fechadas + projeta N+1/T faltantes
                Sync->>DB: commit do cartao
            end
        end
        Sync-->>Run: summary(status=ok|partial)
    end
    Run->>Intel: calculate_burn_rate_velocity(async_session, ref_date=hoje BRT)
    Intel->>DB: Soma source IN (pluggy, pluggy_projected) AND review_status=confirmada (sem abs)
    Intel-->>Run: stats + log E05-M3 por cartao
    Run->>TG: format_telegram_message(stats) + send_telegram_message
    Run-->>Cron: Log E05-M1 (pluggy_sync_summary ... telegram=ok|error)
```

```mermaid
sequenceDiagram
    participant UI as /revisao (web_shell.py)
    participant API as reports.py (POST /api/reports/telegram)
    participant Rpt as report_service.py
    participant Intel as intel_service.py
    participant DB as PostgreSQL
    participant TG as notify_service.py → CallMeBot

    Note over UI,TG: (c) Disparo sob demanda do relatório no Telegram
    UI->>API: POST /api/reports/telegram (Header X-API-Key, reportBtn disabled)
    API->>API: verify_webhook_api_key (401/403 se inválida)
    alt _report_lock já ocupado
        API-->>UI: 409 Conflict (envio em andamento)
    else Lock adquirido (async with _report_lock)
        API->>Rpt: build_and_send_burn_rate_report()
        Rpt->>Intel: calculate_burn_rate_velocity(AsyncSession via build_async_db_url)
        Intel->>DB: Lê confirmadas da fatura atual (BRT) + limites
        Intel-->>Rpt: stats (centavos inteiros)
        Rpt->>TG: format_telegram_message(stats) + send_telegram_message
        alt Exceção inesperada
            API-->>UI: 500 Internal Server Error (log com redact_secrets, msg genérica)
        else Telegram retornou False
            TG-->>Rpt: False
            API-->>UI: 502 Bad Gateway (sem vazar credenciais)
        else Telegram retornou True
            TG-->>Rpt: True
            API-->>UI: 200 OK (status=success)
        end
    end
```

### Ciclo de vida de transações e reconciliação de parcelas Santander

```mermaid
stateDiagram-v2
    [*] --> pendente: Nova tx Pluggy (external_id unico, de-para estatico)
    pendente --> confirmada: POST /api/reviews/batch (confirm + categoria)
    pendente --> ignorada: POST /api/reviews/batch (ignore)
    confirmada --> confirmada: Re-sync Pluggy (atualiza invoice_date/parcelas; trava categoria e status)
    ignorada --> ignorada: Re-sync Pluggy (mantida ignorada)

    [*] --> proj_confirmada: Santander projeta N+1/T (N/T confirmada no DB -> herda categoria)
    [*] --> proj_pendente: Santander projeta N+1/T (N/T ausente ou nao confirmada -> de-para)
    proj_pendente --> proj_confirmada: Bruno confirma na web (mantem is_projected=true ate fechar)
    proj_pendente --> ignorada: Bruno ignora na web
    proj_confirmada --> confirmada: Parcela real chega no fechamento (promocao in-place por projection_key)
    proj_pendente --> pendente: Parcela real chega antes da revisao (promocao in-place por projection_key)
```

### Detalhamento determinístico das regras por banco (`E05-S1`)

1. **Descarte na ingestão (`E05-FR-03`):**
   - *Fantasma Santander:* `billForecastDate` iniciando em `"0001"` e `billPostDate` nulo → descartar.
   - *Pagamento de fatura:* descrição contendo `"pagamento de fatura"`, `"pagamento com saldo"`, `"deb._autom._de_fatura"` ou `"deb autom de fatura"` (case-insensitive), **ou** `amount_cents < 0` com categoria Pluggy em `{"credit card payment", "transfers"}` → descartar.
2. **Recorte temporal (`E05-FR-02`):**
   - Calcular `current_cycle_month` (`YYYY-MM`) pela regra do dia 10 em **BRT (`UTC-3`)**.
   - Calcular `card_open_month` como o mês seguinte ao `dueDate` da última fatura fechada em `/bills` (fallback: `current_cycle_month`).
   - *Transações com `billId != null` (fatura fechada em `/bills`):* ingerir **somente** se `bill.dueDate[:7] >= current_cycle_month` (nunca importa faturas encerradas de ciclos anteriores; captura automaticamente a fatura do ciclo atual quando fecha nos dias 09–10). A última fatura fechada do Santander é lida **apenas em memória** como referência de projeção.
   - *Transações `PENDING` (`billId == null`):*
     - **Santander AA:** alocar `invoice_date` em `card_open_month` (`YYYY-MM-10T00:00:00+00:00`), ignorando `billForecastDate` do mês anterior.
     - **Itaú Azul:** extrair `forecast_month = billForecastDate[:7]`; se válido e `>= card_open_month`, alocar `invoice_date = {forecast_month}-10T00:00:00+00:00` (cobrindo fatura atual e parcelas futuras sem inflar o mês atual); caso ausente ou menor que `card_open_month`, usar `card_open_month`.
3. **Projeção e promoção de parcelas Santander AA (`E05-FR-05`):**
   - Executar **somente** para `card_key == "santander_aa"`.
   - Para cada parcela da última fatura fechada (`last_bill_id`) com `installmentNumber < totalInstallments` e `amount_cents > 0`, calcular `next_inst = installmentNumber + 1`, `merchant_key = normalize_merchant_key(description)` (remove sufixo `XX/YY`, normaliza espaços/minúsculas) e `projection_key = f"santander_aa|{prev_tx_id}|{next_inst}/{total_installments}|{card_open_month}"` (ancorado no UUID `prev_tx_id` da parcela anterior — garante unicidade mesmo em duas compras distintas no mesmo estabelecimento e mesmo valor, mantendo idempotência entre varreduras).
   - Se já existir projeção com o mesmo `projection_key` ou já houver transação real não pareada em `card_open_month` com mesmo `(merchant_key, next_inst, total_installments)` e valor compatível, não duplicar.
   - Buscar no banco a parcela anterior (`card_key == "santander_aa"`, `installment == installmentNumber`, `total_installments == totalInstallments`, `merchant_key` igual):
     - Se encontrada com `review_status == "confirmada"` → criar projeção já `confirmada` herdando `category_name` e `suggested_category`.
     - Caso contrário (ex.: 1º ciclo pós-cutover) → criar projeção como `pendente` usando o de-para estático.
   - **Promoção no fechamento:** ao ingerir uma parcela real do Santander (`external_id` novo), buscar projeção ativa (`is_projected == True`, `card_key == "santander_aa"`, mesmo `installment`, `total_installments`, mês de `invoice_date` e `merchant_key`; em caso de empate de estabelecimento, desempatar pela menor diferença de `amount_cents`). Encontrando, promover o registro in-place (`external_id = real_id`, `hash_signature = f"pluggy:{real_id}"`, `source = "pluggy"`, `is_projected = False`, `projection_key = None`, atualizando `date`/`invoice_date`/`amount_cents`/`description`) **sem tocar** em `category_name`, `suggested_category` ou `review_status`.

## Invariants and decisions

### AD-1 — Corte limpo de `transactions` e isolamento de origem [ADOPTED]
- **Binds:** Migração Alembic (`E05-S1`), `sync_service.py` (`E05-S1`), `reviews.py` (`E05-S2`) e `intel_service.py` (`E05-S3`).
- **Prevents:** Contaminação dos totais Pluggy por linhas legadas do Organizze ou por chamadas acidentais ao webhook Apple Wallet estacionado.
- **Rule:** A migração limpa `transactions` via `DELETE FROM transactions` (mantendo `Limits` intacta), remove `Field(ge=0)` de `Transaction.amount_cents` e adiciona as 8 colunas Pluggy/revisão. Toda consulta de fila de revisão e de burn-rate filtra estritamente `Transaction.source.in_(("pluggy", "pluggy_projected"))`.
- **Why:** Garante precisão de fatura (`E05-KR-1`) e aritmética com sinal (`E05-INV-2`) desde o dia 1 sem complexidade de conciliação legada (histórico antigo permanece no Excel do Bruno).

### AD-2 — Deduplicação por `external_id` e imutabilidade pós-revisão
- **Binds:** `sync_service.py` (`E05-S1`) e `reviews.py` (`E05-S2`).
- **Prevents:** Duplicação quando um lançamento muda de `PENDING` para fatura fechada e sobrescrita de classificações manuais do Bruno em varreduras seguintes.
- **Rule:** Transações reais Pluggy são identificadas univocamente por `external_id` (UUID Pluggy) com `hash_signature = f"pluggy:{external_id}"`. Lançamentos novos nascem `pendente`; em re-syncs, registros já `confirmada` ou `ignorada` preservam integralmente `category_name`, `suggested_category`, `review_status` e `reviewed_at`.
- **Why:** Sustenta `E05-INV-3`, `E05-INV-4` e evita drift de categoria após confirmação manual.

### AD-3 — Motor assimétrico de parcelas por banco (Santander AA vs. Itaú Azul)
- **Binds:** `sync_service.py` (`E05-S1`) e `intel_service.py` (`E05-S3`).
- **Prevents:** Subcontagem de parcelas recorrentes ausentes em `PENDING` no Santander, duplicação no fechamento da fatura e inflação do mês atual por parcelas futuras antecipadas pelo Itaú.
- **Rule:** Apenas `santander_aa` executa projeção de parcelas `N+1/T` a partir da última fatura fechada em memória (`source="pluggy_projected"`, `is_projected=True`, `projection_key` único) e promoção in-place na chegada da parcela real; apenas `itau_azul` usa `billForecastDate` para alocar `invoice_date` na fatura atual e em faturas futuras sem projeções artificiais. Ambos descartam pagamentos de fatura e fantasmas `0001` na ingestão.
- **Why:** Evidenciado nos dados reais do spike (`prototype-plan-meu-pluggy-api.md`) para atingir `E05-KR-1` (`<= R$ 1,00` / `R$ 0,00`) e `E05-INV-5`.

### AD-4 — De-para estático puro da categoria Pluggy para as 17 chaves fixas [ADOPTED]
- **Binds:** Módulo de mapeamento Pluggy (`E05-S1`) e `reviews.py` (`E05-S2`).
- **Prevents:** Categorias inválidas fora de `FALLBACK_LIMITS`, divergência entre ingestão e UI, ou complexidade não solicitada de regras por estabelecimento/ML.
- **Rule:** Converter exclusivamente `pluggy_category.strip().lower()` para uma das 17 chaves exatas de `FALLBACK_LIMITS` (fallback `"outros"`), sem heurísticas por descrição nem aprendizado. Gravar `suggested_category` uma única vez na criação para auditoria de `E05-M2` / `E05-KR-3`.
- **Why:** Alinha literalmente à decisão do Bruno (`3a`) e a `E05-INV-5`, preservando simplicidade e rastreabilidade do acerto inicial.

### AD-5 — Aritmética assinada em centavos e calendário de fechamento em BRT (`UTC-3`)
- **Binds:** `Transaction` (`E05-S1`), `intel_service.py` (`E05-S3`) e `notify_service.py` (`E05-S3`).
- **Prevents:** Estornos somados como gasto positivo (`abs()`), barra de progresso cheia em saldo líquido negativo e virada prematura da fatura às 22h BRT do dia 10 (`01h UTC` do dia 11).
- **Rule:** Persistir compras (`> 0`) e estornos (`< 0`) como inteiros em centavos; em `intel_service.py`, somar apenas `review_status == "confirmada"` sem `abs()` (permitindo `spent_cents < 0` ampliando `remaining_cents`); em `notify_service.py`, calcular percentual da barra de categoria com `max(0.0, c_spent / c_limit)` (sem `abs()`); adotar `BRT = timezone(timedelta(hours=-3))` como data de referência padrão do ciclo dia 10.
- **Why:** Corrige bugs reais identificados no código vivo que violariam `E05-INV-2` e `E05-KR-1`.

### AD-6 — Proteção de leitura/escrita com `X-API-Key`, relatório sob demanda e shell web unificado [ADOPTED]
- **Binds:** `src/app/api/reviews.py` (`E05-S2`), `src/app/api/limits.py` (`E05-S2`), `src/app/api/reports.py` (PR #31), `src/app/api/web_shell.py` (`E05-S2` / PR #31) e `src/app/main.py` (`E05-S2` / PR #31).
- **Prevents:** Exposição pública de compras/estornos na URL do Railway, duplicação de estilo entre telas, gravação parcial em lote, spam/envios simultâneos de relatório no Telegram ou vazamento de credenciais em respostas de erro.
- **Rule:** `/` redireciona para `/revisao`; `/revisao` e `/limites` compartilham o shell HTML5 + CSS/JS inline de `DESIGN.md` em `web_shell.py` (zero CDN, sem texto "Organizze") e o armazenamento local opcional da chave (`localStorage`). `GET /api/reviews/pending`, `POST /api/reviews/batch` e `POST /api/reports/telegram` exigem `Depends(verify_webhook_api_key)`; o SSR de `/revisao` não embute lançamentos; `POST /api/reviews/batch` é atômico e idempotente para reenvios idênticos. Em `/revisao`, o botão **"Gerar relatório no Telegram"** bloqueia cliques repetidos em voo (`isSendingReport` + `reportBtn.disabled = true`), e o servidor protege `POST /api/reports/telegram` com `asyncio.Lock` (`_report_lock`, retornando `409 Conflict` em concorrência), respondendo `502 Bad Gateway` se o Telegram falhar e `500 Internal Server Error` com mensagem genérica e `redact_secrets` nos logs em erros inesperados.
- **Why:** Atende `E05-FR-09`, `E05-FR-10`, `E05-INV-1` e a escolha explícita do Bruno (`1a`) mantendo conveniência no celular via "Lembrar neste aparelho" e disparo instantâneo seguro do relatório.

### AD-7 — Resiliência das varreduras (horária `:30` + 07h/22h BRT), serviço de relatório compartilhado e sanitização obrigatória
- **Binds:** `pluggy_client.py` (`E05-S1`), `sync_service.py` (`E05-S1`), `report_service.py` (PR #31), `run_cron.py` (`E05-S3` / PR #31), `reports.py` (PR #31) e `Dockerfile` (`E05-S3` / PR #31).
- **Prevents:** Exposição de credenciais em logs/tracebacks, loops infinitos de paginação, spam de notificações no Telegram nas varreduras horárias, divergência entre o relatório agendado e o sob demanda, ou falha total do envio Telegram por indisponibilidade pontual do Pluggy.
- **Rule:** `Dockerfile` agenda exatamente 3 entradas em UTC: `0 10 * * *` (07h BRT — `run_jobs()`), `0 1 * * *` (22h BRT — `run_jobs()`) e `30 * * * * --sync-only` (sincronização horária silenciosa — `run_hourly_sync()`, sem burn-rate e sem Telegram), mantendo `env >> /etc/environment` em `entrypoint.sh`. `main(["--sync-only"])` retorna exit code `0` quando `summary.status != "error"` e `1` em `status == "error"` (enquanto o ciclo completo sempre finaliza com `0` após tentar o Telegram). `src/app/services/report_service.py` compartilha `build_async_db_url()` (usada por `run_cron.py` e `report_service.py`) e `build_and_send_burn_rate_report()` (mesma lógica de burn-rate confirmado em centavos/BRT). `pluggy_client.py` usa `httpx.AsyncClient(timeout=30.0)`, máx. 2 retries em erros transitórios (rede/429/5xx, sem retry em 401/403) e teto de 50 páginas por cursor. Tanto os jobs de cron (`run_jobs`, `run_hourly_sync`) quanto o endpoint sob demanda (`reports.py`) aplicam `redact_secrets` + `extract_url_password` sobre `pluggy_client_secret`, `webhook_api_key`, `callmebot_user` e senha da `database_url` (`[REDACTED]`). Em falha de sync, fazer rollback por cartão, registrar log `E05-M1` e, no ciclo completo 07h/22h, deixar `run_cron.py` prosseguir com o relatório Telegram usando o último estado confirmado.
- **Why:** Sustenta `E05-KR-2` (`>= 98%` / `100%` nos 14 ciclos semanais + saúde horária) e `E05-INV-1` sem infra extra nem código duplicado entre cron e API.

## Spine impact and deferred

### Impactos em documentos pais / irmãos
- **[Arquitetura da Iniciativa](../architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md):** O documento legado ainda cita Organizze v2, Pandas/Numpy, dedup por hash como mecanismo primário e ausência de camada web; fica superado para o domínio de faturas pelo presente `arch-epic` (atualização do spine pai opcional, não bloqueante para `E05`).
- **[EXPERIENCE.md](../ux-epic-migracao-meu-pluggy/EXPERIENCE.md) (alinhamento fino com `AD-6`):** Com a leitura de `GET /api/reviews/pending` protegida por `X-API-Key` (`1a`), no primeiro acesso em um aparelho sem chave salva em `localStorage`, a aba `Revisão` exibe um estado limpo de "Informe sua chave de acesso para carregar a fila" + checkbox "Lembrar neste aparelho" + botão `Carregar fila`; nos acessos seguintes no celular do Bruno, carrega direto sem fricção.
- **[AGENTS.md](../../../AGENTS.md):** Após o merge de `E05-S1`/`E05-S3` e do **PR #31** (commit `60452a7` — sincronização Pluggy horária `--sync-only`, `POST /api/reports/telegram` e `src/app/services/report_service.py`), refrescar o contexto do projeto (`bmad-project-context`) removendo referências a `TOKEN_ORGANIZZE`, `valid_cards = [1840776, 2423452]`, `abs()`, `"ignorar"` e `test_organizze_api.py`, e incorporando as novas rotas/serviços e a cadência horária.

### Decisões delegadas ao `bmad-build` (nível de story)
- Divisão interna de arquivos auxiliares do cliente Pluggy (`pluggy_client.py`, `pluggy_categories.py`, schemas Pydantic internos) e organização dos módulos de template HTML compartilhado (`src/app/api/web_shell.py` ou equivalente).
- Fixtures exatas de testes unitários com `respx` e SQLite em memória (incluindo atualização dos testes legados em `tests/services/test_intel_service.py` que hoje têm comentários/constantes desatualizados de `FALLBACK_LIMITS` e removendo `tests/services/test_organizze.py`).
- Remoção física dos arquivos legados e scripts descartáveis (`src/app/services/organizze.py`, `src/app/schemas/organizze.py`, `tests/services/test_organizze.py`, `test_organizze_api.py`, `scripts/spike_pluggy.py`, `scripts/pluggy_proxima_fatura.py`) durante `E05-S1`.

## Open questions

- **E05-ARCH-OQ-1 — Configuração das variáveis `PLUGGY_*` no Railway antes do deploy** *(Dono: Bruno · Quando: antes de subir `E05-S1` em produção · Bloqueia: go-live, não bloqueia implementação/testes)* — Cadastrar `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID_SANTANDER`, `PLUGGY_ITEM_ID_ITAU` (e opcionais `PLUGGY_ACCOUNT_ID_*`) no painel do Railway e remover `TOKEN_ORGANIZZE` antes do primeiro boot após o merge, pois `Settings()` valida as variáveis obrigatórias no import.
- **E05-ARCH-OQ-2 — Exclusão de `movimentacoes_bruno_20240201_20261231.xls` do Git** *(Dono: Bruno · Quando: antes do próximo commit · Bloqueia: segurança de repositório, espelha `E05-OQ-3`)* — Garantir que o arquivo `.xls` na raiz esteja no `.gitignore` ou movido para fora do repositório antes do commit.
