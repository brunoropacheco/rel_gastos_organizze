---
title: "Epic Technical Design — Virada de Ciclo, Visão Dupla e Resiliência Pluggy (E07)"
template: arch-epic
version: 1.0.0
status: final
created: "2026-12-11"
updated: "2026-12-11"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-historico-transacoes/arch-epic-historico-transacoes.md
  - AGENTS.md
  - src/app/main.py
  - src/app/core/config.py
  - src/app/models/transaction.py
  - src/app/schemas/review.py
  - src/app/api/reviews.py
  - src/app/api/reports.py
  - src/app/api/web_shell.py
  - src/app/services/pluggy_categories.py
  - src/app/services/pluggy_client.py
  - src/app/services/sync_service.py
  - src/app/services/intel_service.py
  - src/app/services/notify_service.py
  - src/app/services/report_service.py
  - src/scripts/run_cron.py
---

# Epic Technical Design — Virada de Ciclo, Visão Dupla e Resiliência Pluggy (E07)

## Table of Contents

- [Context and inherited spine](#context-and-inherited-spine) — documentos pais, metas numéricas, invariantes e escopo de E07
- [Codebase grounding](#codebase-grounding) — módulos vivos inspecionados, achados reais (incluindo vulnerabilidades e contratos de teste) e impacto exato por arquivo
- [Story seam contracts](#story-seam-contracts) — arquitetura de módulos, contratos exatos para `E07-S1` (corte dia 8 BRT, reconciliação `prev_cycle_month`, projeção antecipada, herança), `E07-S2` (visão dupla Telegram, compactação CallMeBot, `/revisao`) e `E07-S3` (saúde Pluggy, alertas, higiene HTTP)
- [Data schema and migrations](#data-schema-and-migrations) — confirmação de **zero migração Alembic**, análise de índices e portabilidade PostgreSQL + SQLite
- [Component and state flows](#component-and-state-flows) — sequência ponta a ponta da virada/saúde/Telegram e máquina de estados de alocação e projeção Santander AA
- [Invariants and decisions](#invariants-and-decisions) — decisões arquiteturais vinculantes (`AD-1` a `AD-7`) verificadas contra OKRs e invariantes
- [Security, telemetry and verification plan](#security-telemetry-and-verification-plan) — matriz de segurança, catálogo de telemetria (`E07-M1` a `E07-M4`) e plano detalhado de verificação `pytest`
- [Spine impact and deferred](#spine-impact-and-deferred) — fronteiras com épicos futuros (`E05-OQ-1`), impactos em `AGENTS.md` e decisões delegadas ao `bmad-build`
- [Open questions](#open-questions) — fechamento definitivo de `E07-OQ-1` e `E07-OQ-2`, e registro de `E07-OQ-3`

## Context and inherited spine

- **Documentos de referência:** [Epic PRD — Virada de Ciclo, Visão Dupla e Resiliência Pluggy](../prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md) (`v1.0.0`), [Epic UX Design (E07)](../ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md) (`v1.0.0`), [DESIGN.md (E07)](../ux-epic-virada-ciclo-e-resiliencia-pluggy/DESIGN.md), [EXPERIENCE.md (E07)](../ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md) (`v1.0.0`) e [Epic Technical Design (E06)](../arch-epic-historico-transacoes/arch-epic-historico-transacoes.md) (`v1.0.0`).
- **Apostas e escala:** Aplicação monolítica pessoal em container único no Railway (FastAPI + SQLModel + PostgreSQL + `cron`), sem multi-tenant, sem cache distribuído, sem filas externas e sem bundler frontend separado (HTML5 + CSS/JS inline zero-CDN em `src/app/api/web_shell.py`).
- **Metas numéricas (OKRs) vinculantes do épico:**
  - **Precisão contábil na janela de virada — dias 8–13 (`E07-KR-1`):** Passável `≤ 1` ajuste manual e diferença `≤ R$ 50,00`; Bom `0` parcelas duplicadas, `0` compras em fatura errada pós-`/bills` e diferença `≤ R$ 1,00`; Excelente `0` duplicidades, `100%` reconciliação automática e diferença `= R$ 0,00`.
  - **Entrega confiável da visão dupla nos dias 9 e 10 (`E07-KR-2`):** Passável `≥ 3/4` ciclos sem HTTP 414; Bom `4/4` agendados + sob demanda em 1 mensagem empilhada sem truncamento; Excelente `4/4` + sob demanda com folga de URL e `0` regressões nos dias `1–8` e `11–31`.
  - **Detecção proativa da saúde Open Finance (`E07-KR-3`):** Passável `≥ 95%` das varreduras registrando `pluggy_item_health`; Bom `100%` + `100%` das falhas/`> 24h` sinalizadas no Telegram; Excelente `100%` com `0` falsos positivos e `0` envios indevidos no `:30`.
  - **Zero vazamento em logs HTTP (`E07-KR-4`):** Passável `0` ocorrências de `CALLMEBOT_USER`; Bom `0` ocorrências de `CALLMEBOT_USER`, `itemId` e credenciais Pluggy; Excelente `0` credenciais e `0` linhas `INFO` de `httpx`/`httpcore` expondo texto ou valores do relatório.
- **Invariantes vinculantes:** Sigilo absoluto de credenciais e privacidade financeira em logs (`E07-INV-1`), Aritmética em centavos inteiros assinados sem `abs()` (`E07-INV-2`), Imutabilidade pós-revisão (`E07-INV-3`), Silêncio estrito do job horário `:30` / `--sync-only` (`E07-INV-4`), Isolamento de escopo e zero regressão — apenas `santander_aa`/`itau_azul`, `source="webhook"` isolado, 17 categorias fixas, Itaú Azul via `billForecastDate` sem projeção artificial e dias `1–8`/`11–31` preservando formato único (`E07-INV-5`).
- **Spine herdado de E05/E06 e `AGENTS.md`:** `Session` síncrono (`get_session`) nas rotas FastAPI e `sync_service`; `AsyncSession` (`build_async_db_url`, `asyncpg` + `ssl=require`) em `intel_service`, `report_service` e `run_cron.py`; proteção via `Depends(verify_webhook_api_key)`; redação defensiva via `redact_secrets` + `extract_url_password`; `_report_lock` (`asyncio.Lock`) em `src/app/api/reports.py`; docstrings em português; testes unitários em SQLite em memória (`pytest tests/`).
- **Fronteira explícita de escopo:** Não tocar `/transacoes`, `/limites`, `POST /api/reviews/batch`, nem a regra de alocação do Itaú Azul; não criar migração Alembic; não enviar duas mensagens separadas no Telegram nos dias 9–10; manter `E05-OQ-1` (webhook Apple Wallet / iOS Shortcuts) estacionado.

## Codebase grounding

Inspeção direta linha a linha dos módulos vivos e testes existentes no repositório antes de fechar os contratos:

| Área | Arquivo vivo inspecionado | Realidade atual, achados críticos e ajuste exato no E07 |
| --- | --- | --- |
| **Cliente Meu Pluggy** | [pluggy_client.py](../../../src/app/services/pluggy_client.py) | Implementa `PluggyClient` assíncrono com `authenticate()`, `fetch_credit_accounts()`, `fetch_bills()` e `fetch_transactions()`, usando `redact_secrets()` em `_request_json()`. Não consulta `GET /items/{itemId}` nem define estrutura de saúde. **Ação (`E07-S3`):** adicionar `PluggyItemHealth`, constantes de status, `evaluate_item_health()` e `PluggyClient.fetch_item(item_id)` garantindo que `item_id` nunca vaze em erros/logs. |
| **Motor de sync & projeção** | [sync_service.py](../../../src/app/services/sync_service.py) | • L499–L501: `if bill_month and bill_month < current_cycle_month: skipped_historical += 1; continue` — descarta `prev_cycle_month` quando `/bills` fecha nos dias 11–13.<br>• L515–L517: `PENDING` Santander vai sempre para `card_open_month` (ignora corte real do dia 8 BRT).<br>• L436: `_find_previous_confirmed_installment` restringe fallback a `Transaction.external_id.is_(None)`, quebrando herança quando `external_id` muda entre `PENDING` e `POSTED`.<br>• L614: projeção Santander depende exclusivamente de `last_bill_id`, sem projeção antecipada nos dias 9–10 nem quando `card_open_month < current_cycle_month`, e checa apenas `projection_key` + parcelas reais (sem deduplicação 1-para-1 contra projeções existentes).<br>• L764–L778: `_runtime_secrets()` ainda não inclui `pluggy_item_id_santander`/`pluggy_item_id_itau` para redação.<br>**Ação (`E07-S1`, `E07-S3`):** adicionar `subtract_one_month`, `compute_santander_pending_invoice_month`, janela de reconciliação `prev_cycle_month` com anti-backfill (`E07-OQ-2`), projeção antecipada com dedup em 3 camadas, correção de `_find_previous_confirmed_installment`, coleta resiliente de saúde via `fetch_item` em `run_sync_and_reconcile` e novo helper read-only `fetch_cards_health()`. |
| **Motor de burn-rate** | [intel_service.py](../../../src/app/services/intel_service.py) | `get_current_month_spent(session, reference_date=None)` e `calculate_burn_rate_velocity(session, projected_fixed_expenses_cents=0, reference_date=None)` calculam apenas o ciclo implícito da `reference_date`. Emitem `cycle_reconciliation cycle=YYYY-MM ...` e somam centavos assinados sem `abs()`. **Ação (`E07-S2`):** adicionar parâmetro opcional retrocompatível `target_cycle_month: Optional[str] = None` em ambas funções e incluir `"cycle_month"` no dict retornado. |
| **Formatador & envio Telegram** | [notify_service.py](../../../src/app/services/notify_service.py) | **Achado 1 (símbolo vivo):** a função existente chama-se **`format_telegram_message(stats)`** (consumida por `report_service.py`, `run_cron.py` e `tests/services/test_notify_service.py`), não `format_burn_rate_report`.<br>**Achado 2 (vazamento de segurança real em L125–L130):** no `except httpx.RequestError` e `except httpx.HTTPStatusError`, `safe_url` mascara `user_alias`, mas **ainda registra `&text=<relatório completo URL-encoded>` no log de erro**!<br>**Ação (`E07-S2`, `E07-S3`):** preservar 100% `format_telegram_message(stats, *, health_alerts=None, ...)` (byte-a-byte sem alertas); adicionar `is_dual_cycle_window`, `build_callmebot_url`, `format_health_alert_block`, `FormattedTelegramReport`, `format_single_cycle_report` e `format_dual_cycle_report` com cascata N0→N3 (`<= 3500` chars); e corrigir `send_telegram_message` para nunca logar a query string (`user=` nem `text=`) em erros HTTP. |
| **Orquestração de relatório** | [report_service.py](../../../src/app/services/report_service.py), [reports.py](../../../src/app/api/reports.py) | `report_service.py` tem apenas `build_async_db_url` e `build_and_send_burn_rate_report()`. `reports.py` chama `await build_and_send_burn_rate_report()` dentro de `_report_lock` (`HTTP 409`) e `tests/api/test_reports.py` monkeypatcha `reports.build_and_send_burn_rate_report` sem argumentos. **Ação (`E07-S2`, `E07-S3`):** extrair `generate_burn_rate_report()` reutilizável (escolhendo single vs. dual conforme `is_dual_cycle_window`) e evoluir `build_and_send_burn_rate_report()` com argumentos 100% opcionais (incluindo consulta rápida `fetch_cards_health()` e log `telegram_report_dispatch`), mantendo `reports.py` praticamente intacto. |
| **Agendador CRON** | [run_cron.py](../../../src/scripts/run_cron.py), [test_run_cron.py](../../../tests/scripts/test_run_cron.py) | `run_jobs()` chama `calculate_burn_rate_velocity`, `format_telegram_message` e `send_telegram_message` diretamente; `tests/scripts/test_run_cron.py` faz `monkeypatch.setattr(run_cron, "send_telegram_message", ...)` e valida prefixo `"pluggy_sync_summary status=... cards=... inserted_pending=..."` e `"hourly_sync_run pluggy_sync_summary ..."`. **Ação (`E07-S2`, `E07-S3`):** chamar `configure_third_party_loggers()` na inicialização; em `run_jobs()`, reutilizar `generate_burn_rate_report(..., health_alerts=...)` usando `sync_summary.item_health` já coletado e manter chamada a `send_telegram_message` no módulo (preservando monkeypatches); manter `run_hourly_sync()` estritamente sem Telegram (`E07-INV-4`). |
| **Fila `/revisao` e Shell web** | [review.py (schema)](../../../src/app/schemas/review.py), [reviews.py](../../../src/app/api/reviews.py), [web_shell.py](../../../src/app/api/web_shell.py) | `SHARED_STYLES` (L30–L32) **já define** `--projected-bg: #132B3E`, `--projected-text: #7DD3FC` e `--projected-border: #1E4A6B`. `render_revisao_html()` (L1218) exibe apenas `formatShortDate(tx.date)`. `PendingReviewsResponse` ainda não expõe `current_cycle_month` e `PendingTransactionItem` não expõe `invoice_month`. **Ação (`E07-S2`):** adicionar campos aditivos `current_cycle_month: str` em `PendingReviewsResponse` e `invoice_month: Optional[str]` em `PendingTransactionItem`; adicionar `.pill-next-invoice` em `SHARED_STYLES` e evoluir `render_revisao_html()` para `dd/mm · Fat. YYYY-MM` + pill `Próx. fatura` sem tocar SSR, `/transacoes` ou `/limites`. |
| **Boot FastAPI & Logging** | [main.py](../../../src/app/main.py) | Não configura níveis de loggers `httpx`/`httpcore`. **Ação (`E07-S3`):** criar helper centralizado `src/app/core/logging.py` (`configure_third_party_loggers()`) e invocá-lo na inicialização de `src/app/main.py` (módulo + `lifespan`) e `src/scripts/run_cron.py`. |
| **Fixtures de teste existentes** | [test_sync_service.py](../../../tests/services/test_sync_service.py) | `_mock_basic_accounts(mock)` usa `respx.mock()` (onde `assert_all_mocked=True` é padrão) e mocka `/auth` e `/accounts`, mas não `/items/{id}`. Além disso, `test_sync_temporal_cutoff_filters_signed_cents_and_itau_forecast` envia uma transação inédita em `prev_cycle_month` (`2026-11` quando `ref=2026-12-04`) esperando `skipped_historical`. **Impacto verificado:** (1) a regra anti-backfill de `E07-OQ-2` mantém o teste de histórico 100% verde; (2) `_mock_basic_accounts` deve receber mocks saudáveis padrão de `GET /items/item-santander` e `GET /items/item-itau` para que a suíte existente reflita o contrato real sem warnings espúrios. |

## Story seam contracts

Contratos compartilhados entre as 3 fatias verticais do PRD (`E07-S1`, `E07-S2` e `E07-S3`), garantindo zero ciclos de importação e 100% de retrocompatibilidade com a suíte atual.

### 1. Arquitetura de módulos e grafo de dependências acíclico

```text
src/app/
├── main.py                        # E07-S3: chama configure_third_party_loggers() no boot/lifespan
├── core/
│   ├── config.py                  # INTACTO (nenhuma nova variável obrigatória)
│   └── logging.py                 # NOVO (E07-S3): configure_third_party_loggers() -> httpx/httpcore WARNING
├── schemas/
│   └── review.py                  # E07-S2: campos aditivos current_cycle_month e invoice_month
├── api/
│   ├── reviews.py                 # E07-S2: popula current_cycle_month e invoice_month em GET /api/reviews/pending
│   ├── web_shell.py               # E07-S2: .pill-next-invoice + dd/mm · Fat. YYYY-MM + Próx. fatura em /revisao
│   ├── reports.py                 # INTACTO (continua chamando build_and_send_burn_rate_report() sob _report_lock)
│   ├── transactions.py            # INTACTO
│   ├── limits.py                  # INTACTO
│   └── webhooks.py                # INTACTO
└── services/
    ├── pluggy_categories.py       # INTACTO (fonte de BRT, CARD_LABELS, PLUGGY_SOURCES, REVIEW_STATUS_*)
    ├── pluggy_client.py           # E07-S3: PluggyItemHealth, evaluate_item_health(), PluggyClient.fetch_item()
    ├── sync_service.py            # E07-S1 + E07-S3: corte dia 8 BRT, prev_cycle_month, projeção antecipada + dedup 3 camadas, herança, coleta de saúde e fetch_cards_health()
    ├── intel_service.py           # E07-S2: target_cycle_month opcional em get_current_month_spent / calculate_burn_rate_velocity
    ├── notify_service.py          # E07-S2 + E07-S3: format_dual_cycle_report, cascata N0..N3 <= 3500, bloco saúde, hardening log CallMeBot
    └── report_service.py          # E07-S2 + E07-S3: generate_burn_rate_report(), build_and_send_burn_rate_report() + telegram_report_dispatch
src/scripts/
└── run_cron.py                    # E07-S2 + E07-S3: configure_third_party_loggers(), visão dupla + alertas em run_jobs(), silêncio estrito em run_hourly_sync()
```

- **Grafo estritamente acíclico:**
  `pluggy_categories` → `pluggy_client` (`PluggyItemHealth`, `evaluate_item_health`, `fetch_item`) → `sync_service` (`fetch_cards_health`, `get_current_cycle_month`, `add_one_month`, `subtract_one_month`) e `notify_service` (importa `PluggyItemHealth` de `pluggy_client`) → `report_service` (importa `intel_service`, `notify_service`, `sync_service`) → `reports.py` / `run_cron.py`.

---

### 2. Contratos de `E07-S1` — Corte real dia 8 BRT, reconciliação `prev_cycle_month`, projeção antecipada e herança (`sync_service.py`)

#### 2.1. Helpers puros de competência e corte real (`E07-FR-01`)

```python
def subtract_one_month(month_str: str) -> str:
    """
    Retrocede uma competência `YYYY-MM` em exatamente um mês (tratando virada de ano).

    Args:
        month_str: Competência no formato `YYYY-MM`.

    Returns:
        Competência do mês anterior no formato `YYYY-MM` (ex.: `"2027-01"` -> `"2026-12"`).
    """


def compute_santander_pending_invoice_month(
    tx_date: datetime,
    card_open_month: str,
) -> str:
    """
    Calcula a competência preliminar (`YYYY-MM`) para uma transação `PENDING`
    (`billId is None`) do Santander AA aplicando o corte real do dia 8 em BRT (`UTC-3`),
    respeitando o piso `card_open_month` para jamais alocar em fatura já fechada.

    Args:
        tx_date: Data/hora da transação (timezone-aware UTC ou convertível para BRT).
        card_open_month: Competência aberta do cartão derivada de `/bills` (`YYYY-MM`).

    Returns:
        Competência preliminar `YYYY-MM` (`max(card_open_month, tx_cycle_month)`).
    """
```

- **Algoritmo vinculante de `compute_santander_pending_invoice_month`:**
  1. Garantir `tx_date` timezone-aware (UTC se naive) e converter para `brt_date = tx_date.astimezone(BRT).date()`.
  2. Se `brt_date.day <= 8`: `tx_cycle_month = f"{brt_date.year:04d}-{brt_date.month:02d}"`.
  3. Se `brt_date.day >= 9`: `tx_cycle_month = add_one_month(f"{brt_date.year:04d}-{brt_date.month:02d}")`.
  4. Retornar `max(card_open_month, tx_cycle_month)` (comparação lexicográfica exata para `YYYY-MM`).
- **Casos de borda obrigatórios:**
  - `2026-12-08 23:30 BRT` (`2026-12-09T02:30:00Z`) com `card_open_month="2026-12"` → `brt_date=2026-12-08` (`day=8`) → `"2026-12"`.
  - `2026-12-09 00:15 BRT` (`2026-12-09T03:15:00Z`) com `card_open_month="2026-12"` → `brt_date=2026-12-09` (`day=9`) → `"2027-01"`.
  - `2026-11-05 12:00 BRT` `PENDING` atrasado com `card_open_month="2026-12"` → `tx_cycle_month="2026-11"` → `max("2026-12", "2026-11") = "2026-12"` (piso respeitado).
  - `raw_tx.get("date")` ausente/inválido em `PENDING` Santander → `parse_pluggy_datetime` usa fallback `month_to_invoice_datetime(card_open_month)` (`dia 10 UTC = dia 9 BRT`), mas para evitar avanço indevido sem data real, **quando `raw_tx.get("date")` é ausente/inválido, fazer fallback direto para `invoice_month = card_open_month`**.
- **Itaú Azul (`spec.card_key == CARD_KEY_ITAU`):** **100% intocado** (`forecast_month` de `billForecastDate` se válido e `>= card_open_month`, senão `card_open_month`).

#### 2.2. Verdade oficial no fechamento (`billId != null`) e regra anti-backfill de `prev_cycle_month` (`E07-FR-02`, `E07-OQ-2`)

Em `_sync_single_card(...)`:
- Calcular `prev_cycle_month = subtract_one_month(current_cycle_month)`.
- Quando `bill_id is not None`:
  1. Resolver `bill = bills_by_id.get(bill_id)` e `bill_month = extract_month(bill.get("dueDate")) if bill else extract_month(raw_tx.get("date"))`.
  2. **Matriz de decisão por `bill_month`:**

| Condição de `bill_month` | Ação em `existing_tx` (mesmo `external_id`) | Ação em projeção (`_find_matching_projection`) | Ação se transação inédita (nem `existing_tx` nem projeção) |
| --- | --- | --- | --- |
| `bill_month < prev_cycle_month` | Não processa: `skipped_historical += 1; continue` | Não processa: `skipped_historical += 1; continue` | `skipped_historical += 1; continue` |
| `bill_month == prev_cycle_month` *(janela de reconciliação pós-fechamento, dias 11–13)* | **Reconcilia:** atualiza `invoice_date = bill_invoice_date` + metadados operacionais (`date`, `amount_cents`, `description`, `installment`, `total_installments`, `pluggy_category`, `card_key`). **Nunca** altera `category_name`, `suggested_category`, `review_status` ou `reviewed_at` (`E07-INV-3`). Se o mês de `invoice_date` mudou, incrementa `invoice_date_corrected += 1`. Incrementa `reconciled += 1`. | **Promove in-place** (se `spec.enable_projection` e `installment`/`total_installments` presentes): atualiza `external_id`, `hash_signature`, `source="pluggy"`, `is_projected=False`, `projection_key=None`, `invoice_date = bill_invoice_date` e metadados operacionais, preservando 100% da decisão revisada (`E07-INV-3`). Incrementa `reconciled += 1`. | **Regra anti-backfill (`E07-OQ-2`):** **NÃO** insere como `pendente` (pois `_pending_cycle_filter()` em `/revisao` oculta `< current_cycle_month` e criaria pendências órfãs invisíveis!). Contabiliza `skipped_historical += 1; continue`. |
| `bill_month >= current_cycle_month` *(ou `bill_month is None` → `card_open_month`)* | **Reconcilia:** prevalece `invoice_date = bill_invoice_date` (corrigindo qualquer alocação preliminar de `PENDING`), preservando integralmente revisão (`E07-INV-3`). Se o mês mudou, incrementa `invoice_date_corrected += 1`. Incrementa `reconciled += 1`. | **Promove in-place** preservando revisão (`reconciled += 1`). | **Insere normalmente** como `review_status="pendente"` com `invoice_date = bill_invoice_date` (`inserted_pending += 1`). |

- **Limitação explícita e determinística de `E07-OQ-2`:** Se a Pluggy trocar o `external_id` de uma compra não-projetada (à vista ou `1/T`) exatamente no fechamento de `prev_cycle_month`, não aplicamos matching heurístico por descrição em itens não-projetados (evita fundir incorretamente duas corridas Uber idênticas no mesmo dia). O registro inédito é contido pela regra anti-backfill; todas as compras que mantêm `external_id` e todas as parcelas projetadas `2/T..T/T` reconciliam automaticamente.

#### 2.3. Projeção antecipada e deduplicação forte em 3 camadas (`E07-FR-03`)

Assinatura evoluída e 100% retrocompatível de `_sync_single_card`:
```python
def _sync_single_card(
    session: Session,
    *,
    spec: CardSyncSpec,
    bills: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    current_cycle_month: str,
    reference_date: Optional[date] = None,
) -> dict[str, int]:
```

Somente quando `spec.enable_projection` é `True` (`santander_aa`):
1. `ref_date = reference_date or datetime.now(BRT).date()`
2. `next_cycle_month = add_one_month(current_cycle_month)`
3. **Etapa 2A — Projeção oficial pós-`/bills` (quando `last_bill_id is not None` e `card_open_month >= current_cycle_month`):**
   - Projeta para `target_month = card_open_month` a partir das transações em `transactions` cujo `creditCardMetadata.billId == last_bill_id` (`1 <= inst_num < total_inst`, `cents > 0`, não fantasma, não pagamento).
   - `prev_invoice_month = subtract_one_month(card_open_month)` passado para `_find_previous_confirmed_installment`.
4. **Etapa 2B — Projeção antecipada a partir do PostgreSQL (`early_targets`):**
   - Monta lista ordenada de alvos ainda sem cobertura de `last_bill_id`:
     - Se `card_open_month < current_cycle_month` *(atraso de `/bills` nos dias 11+ BRT)*: incluir `(source_month=prev_cycle_month, target_month=current_cycle_month)`.
     - Se `ref_date.day in (9, 10)` e `card_open_month < next_cycle_month` *(janela de visão dupla nos dias 9 e 10 BRT)*: incluir `(source_month=current_cycle_month, target_month=next_cycle_month)`.
   - Para cada `(source_month, target_month)` em ordem cronológica:
     - Consulta parcelas fonte no PostgreSQL elegíveis em `source_month`:
       - `Transaction.card_key == spec.card_key` (`"santander_aa"`)
       - `Transaction.source.in_(PLUGGY_SOURCES)` (aceita tanto reais `"pluggy"` quanto projetadas `"pluggy_projected"` — ex.: parcela `2/6` projetada em Dez projeta `3/6` antecipada em Jan se Dez ainda não fechou)
       - `Transaction.installment.is_not(None)` e `Transaction.total_installments.is_not(None)` com `1 <= tx.installment < tx.total_installments`
       - `Transaction.amount_cents > 0` (exclui estornos negativos)
       - `Transaction.review_status != REVIEW_STATUS_IGNORED` (itens ignorados pelo Bruno nunca geram projeção antecipada)
       - `_same_invoice_month(tx.invoice_date, month_to_invoice_datetime(source_month))`
       - Ordenação determinística: `Transaction.id.asc()`.
     - Para cada `source_tx`:
       - `next_inst = source_tx.installment + 1`
       - `source_ref_id = source_tx.external_id or f"db:{source_tx.id}"`
       - `projection_key = f"{spec.card_key}|{source_ref_id}|{next_inst}/{source_tx.total_installments}|{target_month}"`
       - Aplica a **mesma deduplicação forte em 3 camadas** abaixo.
       - Herança de status/categoria: se `source_tx.review_status == REVIEW_STATUS_CONFIRMED` e `source_tx.category_name` válido → nasce `confirmada` herdando `category_name`, `suggested_category` e `reviewed_at` (`projected_confirmed += 1`, `projected_early += 1`); caso contrário (ex.: `source_tx` ainda `pendente`) → nasce `pendente` usando `source_tx.suggested_category or map_pluggy_category(source_tx.pluggy_category)` (`projected_pending += 1`, `projected_early += 1`).
5. **Deduplicação forte em 3 camadas (compartilhada por Etapa 2A e Etapa 2B via helper `_project_installment_if_missing`):**
   Para cada `target_month`, carrega `real_target_installments` (`is_projected == False`, `source in PLUGGY_SOURCES`) e `projected_target_installments` (`is_projected == True`) daquele mês, mantendo conjuntos `paired_real_ids: set[int]` e `paired_projected_ids: set[int]` (pareamento 1-para-1):
   - **Camada 1 (`projection_key` exata):** se existir `Transaction.projection_key == projection_key`, marca seu `id` em `paired_projected_ids` e `continue`.
   - **Camada 2 (parcela real `is_projected == False` em `target_month`, 1-para-1):** busca em `real_target_installments` não pareadas onde `installment == next_inst`, `total_installments == total_inst`, `normalize_merchant_key(tx.description) == merchant_key` e `_amounts_compatible(tx.amount_cents, cents)`. Escolhe `min(..., key=lambda t: (abs(t.amount_cents - cents), t.id or 0))`; se existir, marca em `paired_real_ids` e `continue`.
   - **Camada 3 (projeção existente `is_projected == True` em `target_month`, 1-para-1):** busca em `projected_target_installments` não pareadas onde `installment == next_inst`, `total_installments == total_inst`, `normalize_merchant_key(tx.description) == merchant_key` e `_amounts_compatible(tx.amount_cents, cents)`. Escolhe `min(..., key=lambda t: (abs(t.amount_cents - cents), t.id or 0))`; se existir, marca em `paired_projected_ids` e `continue`.
   - **Ao inserir a nova projeção:** executa `session.add(projected_tx); session.flush()`, adiciona à lista `projected_target_installments` e registra `projected_tx.id` em `paired_projected_ids` (evita colisão intra-lote e garante pareamento 1-para-1 correto mesmo para 2 compras gêmeas do mesmo lojista no mesmo valor).

#### 2.4. Correção de herança em `_find_previous_confirmed_installment` (`E07-FR-04`)

```python
def _find_previous_confirmed_installment(
    session: Session,
    *,
    prev_tx_id: Optional[str],
    card_key: str,
    prev_installment: int,
    total_installments: int,
    merchant_key: str,
    amount_cents: int,
    prev_invoice_month: Optional[str] = None,
) -> Optional[Transaction]:
```

- **Regra corrigida:**
  1. Se `prev_tx_id` for informado, consultar `Transaction.external_id == prev_tx_id`:
     - Se encontrado (`by_ext is not None`): retornar `by_ext` **somente se** `by_ext.review_status == REVIEW_STATUS_CONFIRMED`; caso contrário (`ignorada` ou `pendente`), retornar **`None` imediatamente** (impede auto-confirmar parcela seguinte de item explicitamente ignorado ou ainda pendente!).
  2. Fallback quando `by_ext is None` (ex.: Pluggy mudou `external_id` de `PENDING` para `POSTED` na compra `1/T`, ou projeção anterior):
     - Consultar `Transaction` com:
       - `Transaction.card_key == card_key`
       - `Transaction.source.in_(PLUGGY_SOURCES)`
       - `Transaction.installment == prev_installment`
       - `Transaction.total_installments == total_installments`
       - `Transaction.review_status == REVIEW_STATUS_CONFIRMED`
       - **(Removida a restrição `Transaction.external_id.is_(None)` da L436!)**
     - Filtrar por `normalize_merchant_key(tx.description) == merchant_key` e `_amounts_compatible(tx.amount_cents, amount_cents)`.
     - Desempate determinístico:
       1. Preferência de competência: `0` se `prev_invoice_month` foi informado e `_same_invoice_month(tx.invoice_date, month_to_invoice_datetime(prev_invoice_month))`, senão `1`.
       2. Menor diferença absoluta de centavos: `abs(tx.amount_cents - amount_cents)`.
       3. Registro mais recente: `-(tx.id or 0)`.

---

### 3. Contratos de `E07-S2` — Burn-rate por competência, visão dupla Telegram e selo de fatura em `/revisao`

#### 3.1. Generalização retrocompatível de `intel_service.py` (`E07-FR-05`)

```python
async def get_current_month_spent(
    session: AsyncSession,
    reference_date: Optional[datetime.date] = None,
    target_cycle_month: Optional[str] = None,
) -> dict:
    """
    Consolida gastos confirmados (centavos assinados sem `abs()`) do ciclo atual
    ou da competência explícita `target_cycle_month` (`YYYY-MM`).
    """


async def calculate_burn_rate_velocity(
    session: AsyncSession,
    projected_fixed_expenses_cents: int = 0,
    reference_date: Optional[datetime.date] = None,
    target_cycle_month: Optional[str] = None,
) -> dict:
    """
    Calcula Burn-Rate Velocity para o ciclo implícito de `reference_date` (BRT)
    ou para `target_cycle_month` explícito (`YYYY-MM`), mantendo aritmética
    inteira assinada e compatibilidade integral com chamadores existentes.
    """
```

- Quando `target_cycle_month` é informado (validado contra `^\d{4}-(0[1-9]|1[0-2])$`, `ValueError` se inválido):
  - `target_year = int(target_cycle_month[:4])`, `target_month = int(target_cycle_month[5:7])`.
  - `end_date = datetime.date(target_year, target_month, 10)`.
  - `days_remaining = (end_date - reference_date).days` (ex.: em `2026-12-09` com `target_cycle_month="2027-01"` → `end_date=2027-01-10` → `days_remaining=32`; em `2026-12-10` → `31`; em `2026-12-09` com `"2026-12"` → `1`; em `2026-12-10` com `"2026-12"` → `0`).
  - Mantém o log `cycle_reconciliation cycle=%04d-%02d ...` para cada competência consultada (fornecendo auditoria de ambas as faturas nos dias 9 e 10!).
  - Retorno preserva todas as chaves existentes e acrescenta `"cycle_month": f"{target_year:04d}-{target_month:02d}"`.

#### 3.2. Formatação única, visão dupla empilhada e cascata de compactação CallMeBot (`notify_service.py`, `E07-FR-05`, `E07-FR-06`, `E07-FR-09`)

```python
MAX_CALLMEBOT_URL_LEN: int = 3500
PT_BR_MONTH_ABBR: tuple[str, ...] = (
    "", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
    "Jul", "Ago", "Set", "Out", "Nov", "Dez",
)


@dataclass(frozen=True)
class FormattedTelegramReport:
    """Resultado estruturado da formatação do relatório Telegram para telemetria segura."""

    text: str
    mode: Literal["single", "dual"]
    cycles: tuple[str, ...]
    compaction_level: int  # 0 (padrão) .. 3 (resumo executivo)
    compacted: bool
    encoded_len: int       # len(build_callmebot_url(user_alias, text))
    alerts_count: int


def is_dual_cycle_window(reference_date: date) -> bool:
    """Retorna `True` exclusivamente nos dias 9 e 10 do mês (em BRT)."""
    return reference_date.day in (9, 10)


def build_callmebot_url(user_alias: str, text: str) -> str:
    """Monta a URL GET do CallMeBot com `urllib.parse.quote` (fonte única de medição)."""
    encoded_user = urllib.parse.quote(user_alias)
    encoded_text = urllib.parse.quote(text)
    return f"https://api.callmebot.com/text.php?user={encoded_user}&text={encoded_text}"


def format_health_alert_block(health_alerts: Sequence[PluggyItemHealth]) -> str:
    """
    Formata o bloco conciso `⚠️ *Sincronização Open Finance:*` para o rodapé do Telegram
    ordenando sempre `Santander AA` antes de `Itaú Azul`, sem `itemId` nem códigos crus.
    """


def format_telegram_message(
    stats: Dict[str, Any],
    *,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    max_url_len: int = MAX_CALLMEBOT_URL_LEN,
    user_alias: Optional[str] = None,
) -> str:
    """
    Preserva byte-a-byte o relatório de fatura única nos dias 1–8 e 11–31 (anexando
    o bloco opcional de saúde no rodapé se `health_alerts` não vazio e aplicando
    rede de segurança progressiva somente se `len(url) > max_url_len`).
    """


def format_single_cycle_report(
    stats: Dict[str, Any],
    *,
    cycle_month: str,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    max_url_len: int = MAX_CALLMEBOT_URL_LEN,
    user_alias: Optional[str] = None,
) -> FormattedTelegramReport:
    """Empacota `format_telegram_message` com metadados exatos para `telegram_report_dispatch`."""


def format_dual_cycle_report(
    current_cycle_data: Dict[str, Any],
    next_cycle_data: Dict[str, Any],
    *,
    reference_date: date,
    current_cycle_month: str,
    next_cycle_month: str,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    max_url_len: int = MAX_CALLMEBOT_URL_LEN,
    user_alias: Optional[str] = None,
) -> FormattedTelegramReport:
    """
    Monta 1 única mensagem empilhada (Bloco 1 Fatura Atual + Bloco 2 Próxima Fatura +
    status geral + bloco opcional de saúde Open Finance) para os dias 9 e 10 em BRT,
    aplicando a cascata determinística Nível 0 -> Nível 1 -> Nível 2 -> Nível 3 até
    satisfazer `len(build_callmebot_url(user, text)) <= max_url_len`.
    """
```

- **Regras vinculantes do formatador duplo (espelhando 100% [ux-epic-virada-ciclo-e-resiliencia-pluggy.md](../ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md) e [EXPERIENCE.md](../ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md)):**
  - `effective_user = user_alias if user_alias is not None else (settings.callmebot_user or "")`.
  - **Cabeçalho:** `📊 *Virada de Ciclo — DD/MM*`.
  - **Bloco 1 (Fatura Atual):** `🔒 *Fatura Atual — <Mês>/<AAAA>* (fecha em 1d)` no dia 9 BRT ou `(fecha hoje)` no dia 10 BRT; barra de 10 blocos `[████████░░] XX% · Gasto: R$ X / R$ Y`; `💵 Saldo restante: R$ Z` (com `-R$` se `< 0`).
    - Nível 0: `📌 *Atenção:*` listando estouradas (`remaining_cents < 0`, ordenadas do menor/pior saldo para o maior, formato `- <Cat>: -R$ X,XX estourou`) seguidas de pressionadas (`limit_cents > 0`, `spent_cents / limit_cents >= 0.80`, `remaining_cents >= 0`, ordenadas por maior percentual decrescente, formato `- <Cat>: R$ X,XX livre`), limite 6 linhas (+ `(+N outras)` se houver mais); ou `✅ Nenhuma categoria estourada.` quando 0 estouradas e 0 pressionadas.
    - Nível 1: `📌 *Estouradas (atual):*` apenas estouradas (`- <Cat>: -R$ X,XX`); omitido se 0 estouradas.
    - Nível 2: `📌 *Estouradas (atual):*` até 3 piores estouradas (+ `(+N estouradas)` se houver mais).
    - Nível 3: sem subbloco de categorias no Bloco 1.
  - **Bloco 2 (Próxima Fatura):** `🚀 *Próxima Fatura — <Mês>/<AAAA>* (em andamento)`; barra de 10 blocos `[██░░░░░░░░] XX% · Comprometido: R$ X / R$ Y`; `💵 Saldo: R$ Z · ⏳ <N>d · 🎯 R$ W/dia`; `💳 Parcelados: <N> · ✅ Última parcela: <M>`.
    - Próxima fatura zerada (`total_spent_cents == 0` e todas categorias com `spent_cents == 0`): em N0/N1/N2 exibe `📋 *Por categoria:*` + `- Todas as <N> categorias ativas com 100% do limite livre.`.
    - Nível 0 / Nível 1: `📋 *Por categoria:*` com todas as categorias ativas (`categories_data` em ordem alfabética) sem barras Unicode (`- <Cat>: R$ X,XX livre` ou `- <Cat>: -R$ X,XX estourou`).
    - Nível 2: `📋 *Com gasto (próxima):*` apenas categorias com `spent_cents != 0` ou `remaining_cents < 0` + `(+N categorias sem gasto)` se houver zeradas.
    - Nível 3: sem lista de categorias + linha `📋 Detalhes por categoria omitidos por limite de tamanho.`.
  - **Rodapé de status geral:** precedência exata definida em [EXPERIENCE.md](../ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md) (ambas estouradas → apenas atual → apenas próxima → meta diária da próxima `< 0` → `🔥 Mantenha o foco!`).
  - **Bloco de saúde Open Finance (rodapé):** incluído em **todos** os níveis (0, 1, 2, 3), nunca descartado nem truncado, filtrando apenas itens com `h.is_alert == True`, ordenados por `Santander AA` → `Itaú Azul`.
  - **Medição exata:** testa `level = 0, 1, 2, 3` e escolhe o primeiro com `len(build_callmebot_url(effective_user, text)) <= max_url_len` (se até o nível 3 exceder apenas por `user_alias` artificialmente gigante em teste, retorna o nível 3 completo sem nunca cortar no meio de uma linha).

#### 3.3. Orquestração única entre CRON (`run_cron.py`) e sob demanda (`report_service.py`)

```python
async def generate_burn_rate_report(
    async_session: AsyncSession,
    *,
    reference_date: Optional[date] = None,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
) -> FormattedTelegramReport:
    """
    Calcula o burn-rate (único nos dias 1–8/11–31; duplo nos dias 9–10 em BRT)
    e retorna o `FormattedTelegramReport` pronto para envio e telemetria.
    """


async def build_and_send_burn_rate_report(
    *,
    reference_date: Optional[date] = None,
    health_alerts: Optional[Sequence[PluggyItemHealth]] = None,
    check_pluggy_health: bool = True,
) -> bool:
    """
    Disparo completo usado por `POST /api/reports/telegram` (chamável sem argumentos).
    Quando `health_alerts is None` e `check_pluggy_health=True`, consulta rapidamente
    `fetch_cards_health()` (timeout 5s, 0 retries, degradação graciosa para `[]`).
    Emite `telegram_report_dispatch` sem expor segredos nem texto do relatório.
    """
```

- **Regra em `run_cron.py`:**
  - `run_jobs()` (07h/22h BRT) passa `health_alerts = [h for h in sync_summary.item_health if h.is_alert]` para `generate_burn_rate_report(async_session, health_alerts=health_alerts)` (sem chamar `/items` novamente!) e envia via `send_telegram_message(report.text)` (mantendo compatibilidade total com `monkeypatch.setattr(run_cron, "send_telegram_message", ...)` em `tests/scripts/test_run_cron.py`), registrando `telegram_report_dispatch` antes do log final `pluggy_sync_summary ... telegram=<ok|error>`.
  - `run_hourly_sync()` (`--sync-only`) **nunca** importa ou invoca envio Telegram (`E07-INV-4`).

#### 3.4. Contrato de `/revisao` e `GET /api/reviews/pending` (`E07-FR-07`)

- **Extensão aditiva em `src/app/schemas/review.py`:**
  ```python
  class PendingTransactionItem(BaseModel):
      id: int
      date: datetime
      invoice_date: Optional[datetime] = None
      invoice_month: Optional[str] = None          # NOVO (E07-S2): "YYYY-MM" ou None
      card_key: str
      card_label: str
      description: str
      amount_cents: int
      installment: Optional[int] = None
      total_installments: Optional[int] = None
      is_projected: bool
      suggested_category: str
      category_name: str


  class PendingReviewsResponse(BaseModel):
      status: Literal["success"] = "success"
      pending_count: int
      current_cycle_month: str                     # NOVO (E07-S2): fonte única BRT do backend
      categories: list[str]
      items: list[PendingTransactionItem]
  ```
- **`src/app/api/reviews.py`:**
  - `list_pending_reviews` calcula `current_cycle_month = get_current_cycle_month()`, preenche `invoice_month=f"{tx.invoice_date.year:04d}-{tx.invoice_date.month:02d}" if tx.invoice_date else None` em cada item e devolve `current_cycle_month=current_cycle_month` na resposta (100% aditivo, zero quebra para clientes/testes existentes).
- **`src/app/api/web_shell.py`:**
  - Adicionar em `SHARED_STYLES`:
    ```css
    .pill-next-invoice {
      background: var(--projected-bg);
      color: var(--projected-text);
      border: 1px solid var(--projected-border);
    }
    ```
  - Em `render_revisao_html()`:
    - Guardar `let currentCycleMonth = '';` preenchido por `data.current_cycle_month || ''` no carregamento de `GET /api/reviews/pending`.
    - Helper `extractInvoiceMonth(tx)`: usa `tx.invoice_month` se casar `/^\d{4}-\d{2}$/`, senão `String(tx.invoice_date).slice(0, 7)` se casar `/^\d{4}-\d{2}$/` (sem deslocamento `-3h`), senão `''`.
    - `.tx-date`: renderiza `invoiceMonth ? `${formatShortDate(tx.date)} · Fat. ${escapeHtml(invoiceMonth)}` : formatShortDate(tx.date)`.
    - Renderizar `<span class="pill pill-next-invoice" title="Entra na próxima fatura (${escapeHtml(invoiceMonth)})">Próx. fatura</span>` exclusivamente quando `invoiceMonth && currentCycleMonth && invoiceMonth > currentCycleMonth`.
    - Ordem fixa em `.tx-pills` conforme [DESIGN.md](../ux-epic-virada-ciclo-e-resiliencia-pluggy/DESIGN.md): `pill-santander`/`pill-itau` → `.tx-date` → `.pill-next-invoice` → `.pill-installment` → `.pill-projected` (se `tx.is_projected`) → `.pill-refund` → `.pill-modified`.
    - Zero dados financeiros no HTML SSR; `/transacoes` e `/limites` 100% intocados.

---

### 4. Contratos de `E07-S3` — Saúde dos itens Pluggy (`GET /items/{itemId}`), alerta sob demanda e higiene de logs HTTP

#### 4.1. `PluggyClient.fetch_item`, `PluggyItemHealth` e `evaluate_item_health` (`pluggy_client.py`, `E07-FR-08`)

```python
DEFAULT_STALE_THRESHOLD_HOURS: float = 24.0
HEALTHY_ITEM_STATUSES: frozenset[str] = frozenset({"UPDATED", "UPDATING"})
AUTH_ERROR_ITEM_STATUSES: frozenset[str] = frozenset({
    "LOGIN_ERROR",
    "WAITING_USER_INPUT",
    "USER_INPUT_TIMEOUT",
    "CONSENT_EXPIRED",
})
AUTH_ERROR_EXECUTION_STATUSES: frozenset[str] = frozenset({
    "LOGIN_ERROR",
    "WAITING_USER_INPUT",
    "USER_INPUT_TIMEOUT",
    "INVALID_CREDENTIALS",
    "ACCOUNT_LOCKED",
    "CONSENT_EXPIRED",
})
ERROR_EXECUTION_STATUSES: frozenset[str] = AUTH_ERROR_EXECUTION_STATUSES | frozenset({
    "ERROR",
    "OUTDATED",
    "SITE_NOT_AVAILABLE",
    "CONNECTION_ERROR",
    "MERGE_ERROR",
})


@dataclass(frozen=True)
class PluggyItemHealth:
    """Snapshot sanitizado da saúde de um item bancário no Meu Pluggy (sem `itemId`)."""

    card_key: str
    card_label: str
    status: str
    execution_status: Optional[str]
    last_updated_at: Optional[datetime]
    stale_hours: Optional[float]
    is_alert: bool
    alert_reason: Optional[Literal["auth_error", "stale", "unavailable"]]


def evaluate_item_health(
    raw_item: dict[str, Any],
    *,
    card_key: str,
    card_label: str,
    now_utc: Optional[datetime] = None,
    stale_threshold_hours: float = DEFAULT_STALE_THRESHOLD_HOURS,
) -> PluggyItemHealth:
    """
    Classifica a saúde de um item Pluggy a partir do payload de `GET /items/{itemId}`.
    Precedência: (1) auth_error -> (2) status/executionStatus não saudável ->
    (3) lastUpdatedAt ausente/inválido -> (4) stale_hours > 24.0 -> (5) saudável.
    """
```

- **Método novo em `PluggyClient`:**
  ```python
  async def fetch_item(self, item_id: str) -> dict[str, Any]:
      """
      Consulta metadados operacionais de saúde de um item (`GET /items/{item_id}`).
      Mascaramento defensivo garante que `item_id` não vaze em erros ou logs.
      """
  ```
  - Internamente adiciona `item_id` à lista de redação efetiva na chamada para que `safe_path` vire `/items/[REDACTED]` em qualquer log de warning ou `PluggySyncError`.
  - Em `run_sync_and_reconcile` (`sync_service.py`):
    - Para cada `spec` em `card_specs`, antes de buscar contas/faturas, executa `raw_item = await active_client.fetch_item(spec.item_id)` dentro de um bloco `try/except Exception` isolado:
      - Sucesso: chama `evaluate_item_health(...)`, anexa em `summary.item_health`, e emite o log seguro:
        `pluggy_item_health card=<card_key> status=<status> execution_status=<exec|none> stale_hours=<float|none> alert=<true|false>`
      - Falha (`PluggySyncError`, timeout, erro de rede): emite `logger.warning("Falha ao consultar saúde do item Pluggy para %s: %s", spec.card_key, safe_msg)` (sem `item_id` nem segredos!) e **prossegue normalmente** com `fetch_credit_accounts`, `fetch_bills` e `fetch_transactions`.

#### 4.2. Consulta rápida read-only para disparo sob demanda (`fetch_cards_health` — fecha `E07-OQ-1`)

```python
async def fetch_cards_health(
    *,
    client: Optional[PluggyClient] = None,
    now_utc: Optional[datetime] = None,
    timeout: float = 5.0,
) -> list[PluggyItemHealth]:
    """
    Consulta read-only e com degradação graciosa de `GET /items/{itemId}` para
    `Santander AA` e `Itaú Azul`, usada exclusivamente pelo disparo sob demanda
    (`POST /api/reports/telegram`). Em caso de falha de autenticação ou rede,
    registra warning sanitizado e retorna os itens obtidos (ou lista vazia),
    sem jamais impedir o envio do relatório financeiro.
    """
```

- Usa `PluggyClient(..., timeout=timeout, max_retries=0, extra_secrets=...)`.
- Executa `fetch_item` dos 2 cartões em paralelo com `asyncio.gather(..., return_exceptions=True)` (overhead típico `300–700 ms`; teto absoluto `5 s`).
- Registra `pluggy_item_health` para cada cartão obtido e devolve apenas a lista (o chamador filtra `[h for h in health if h.is_alert]`).

#### 4.3. Helper centralizado de higiene de logs HTTP (`src/app/core/logging.py`, `E07-FR-10`)

```python
import logging

THIRD_PARTY_LOGGERS: tuple[str, ...] = ("httpx", "httpcore")


def configure_third_party_loggers(level: int = logging.WARNING) -> None:
    """
    Rebaixa loggers HTTP de terceiros (`httpx` e `httpcore`) para `WARNING`,
    impedindo o registro de URLs com `CALLMEBOT_USER`, `itemId` e texto do
    relatório financeiro em logs `INFO` de produção.

    Args:
        level: Nível mínimo de log desejado (padrão: `logging.WARNING`).

    Returns:
        None.
    """
    for logger_name in THIRD_PARTY_LOGGERS:
        logging.getLogger(logger_name).setLevel(level)
```

- **Pontos de chamada obrigatórios:**
  1. `src/app/main.py`: no nível de módulo (logo após imports) **e** na abertura do `lifespan` (protege contra reconfigurações de logging do `uvicorn`).
  2. `src/scripts/run_cron.py`: imediatamente após `logging.basicConfig(...)` (antes de qualquer `asyncio.run(...)` ou chamada HTTP).
- **Hardening complementar em `notify_service.send_telegram_message`:**
  - Substituir o log de `safe_url` em `except httpx.RequestError` e `except httpx.HTTPStatusError` por URL sem query string (`"https://api.callmebot.com/text.php"`), eliminando definitivamente a exposição do parâmetro `text=...` (conteúdo integral do relatório financeiro) mesmo em cenários de falha de rede ou HTTP 4xx/5xx.

## Data schema and migrations

### Decisão vinculante: zero migração Alembic no Épico 7 (`AD-5`)

A revisão Alembic atual (`9b7d2e4c1a80_pluggy_cutover_schema.py`) já contém **100%** das colunas e índices necessários para todas as 3 stories de `E07`:

| Requisito / Operação E07 | Colunas / Índices existentes em `transactions` | Necessita DDL? |
| --- | --- | --- |
| Alocação `PENDING` Santander dia 8 BRT + correção de `invoice_date` por `billId` oficial (`E07-FR-01`, `E07-FR-02`) | `invoice_date`, `date`, `external_id` (`UNIQUE`), `card_key` (`ix_transactions_card_key`), `review_status` (`ix_transactions_review_status`) | **Não** |
| Projeção antecipada Santander a partir do PostgreSQL + deduplicação em 3 camadas (`E07-FR-03`) | `is_projected`, `projection_key` (`UNIQUE`), `installment`, `total_installments`, `card_key`, `invoice_date`, `source`, `review_status` (`ix_transactions_review_invoice`) | **Não** |
| Herança em `_find_previous_confirmed_installment` sem `external_id IS NULL` (`E07-FR-04`) | `card_key`, `installment`, `total_installments`, `review_status`, `source`, `external_id`, `invoice_date` | **Não** |
| Burn-rate para competência explícita `target_cycle_month` (`E07-FR-05`) | `ix_transactions_review_invoice (review_status, invoice_date)`, `source`, `amount_cents`, `category_name` | **Não** |
| Selo `Fat. YYYY-MM` e `current_cycle_month` em `/revisao` (`E07-FR-07`) | `invoice_date` já persistido e lido em `GET /api/reviews/pending` | **Não** |
| Saúde dos itens Pluggy em cron (`run_jobs`) e sob demanda (`POST /api/reports/telegram`) (`E07-FR-08`, `E07-FR-09`, `E07-OQ-1`) | Lido diretamente de `GET /items/{itemId}` (reaproveitado do sync no cron; leitura rápida read-only com timeout 5s sob demanda) | **Não** |

- **Zero risco de downtime ou rollback de schema:** O deploy de `E07` é puramente de código de aplicação, totalmente reversível por rollback de imagem Docker sem alterar o PostgreSQL.

### Notas de compatibilidade PostgreSQL + SQLite

1. **`_same_invoice_month(dt_a, dt_b)`:** Já compara apenas `.year` e `.month` ignorando `tzinfo`, funcionando identicamente no PostgreSQL (`timestamptz`) e no SQLite (datetimes naive).
2. **`compute_santander_pending_invoice_month`:** Sempre normaliza `tx_date` naive para `timezone.utc` antes de chamar `.astimezone(BRT)` — evita `TypeError` ou interpretação no timezone local da máquina em testes SQLite.
3. **`extract("year" / "month", Transaction.invoice_date)` em `intel_service.py`:** Mantém portabilidade completa entre PostgreSQL (`asyncpg`) e SQLite (`aiosqlite`), exatamente como já validado em `tests/services/test_intel_service.py`.
4. **Sessão síncrona vs. assíncrona:** `sync_service.py` e `reviews.py` permanecem em `Session` síncrono; `intel_service.py`, `report_service.py` e etapa de cálculo de `run_cron.py` permanecem em `AsyncSession`, respeitando integralmente `AGENTS.md`.

## Component and state flows

### 1. Fluxo ponta a ponta — Saúde Pluggy, Virada de Ciclo, Visão Dupla e Isolamento do `:30`

```mermaid
sequenceDiagram
    participant Cron as CRON (:30 e 07h/22h BRT)
    participant Web as /revisao e /api/reports/telegram
    participant Sync as sync_service + pluggy_client
    participant Pluggy as API Meu Pluggy
    participant DB as PostgreSQL (Railway)
    participant Report as report_service + intel_service + notify_service
    participant TG as Telegram (CallMeBot)

    Note over Cron,DB: Varredura Pluggy (:30 silenciosa ou 07h/22h BRT)
    Cron->>Sync: run_sync_and_reconcile(session)
    Sync->>Pluggy: POST /auth + GET /items/[REDACTED] (Santander AA e Itaú Azul)
    Pluggy-->>Sync: status, executionStatus, lastUpdatedAt (ou erro degradado)
    Sync->>Sync: evaluate_item_health() + log seguro pluggy_item_health
    Sync->>Pluggy: GET /accounts, /bills, /v2/transactions
    Pluggy-->>Sync: Faturas fechadas + PENDING
    Sync->>DB: PENDING Santander (dia<=8 atual / dia>=9 seguinte >= card_open_month)
    Sync->>DB: billId oficial >= prev_cycle_month (corrige invoice_date, promove in-place, anti-backfill inéditos em prev)
    Sync->>DB: Projeta parcelas Santander N+1/T (pós-/bills + antecipada dia 9-10 ou atraso /bills; dedup 3 camadas)

    alt Modo --sync-only (minuto :30)
        Cron->>Cron: Log hourly_sync_run pluggy_sync_summary (ZERO Telegram)
    else Ciclo completo 07h/22h BRT
        Cron->>Report: generate_burn_rate_report(health_alerts=sync_summary.item_health)
        Report->>DB: calculate_burn_rate_velocity (1 ciclo ou 2 ciclos se dia 9/10 BRT)
        DB-->>Report: Estatísticas em centavos assinados
        Report->>Report: Formata única ou dupla empilhada (cascata N0..N3 <= 3500 chars) + bloco saúde rodapé
        Report->>TG: GET CallMeBot (httpx/httpcore em WARNING)
        TG-->>Report: 200 OK -> log telegram_report_dispatch (sem texto/segredos)
        Cron->>Cron: Log pluggy_sync_summary ... telegram=ok
    end

    Note over Web,TG: Disparo sob demanda (POST /api/reports/telegram)
    Web->>Sync: fetch_cards_health(timeout=5s, retries=0) sob _report_lock
    Sync->>Pluggy: GET /items/[REDACTED] paralelo (degrada graciosamente se falhar)
    Web->>Report: generate_burn_rate_report(health_alerts) -> send_telegram_message()
    Report->>TG: GET CallMeBot (mesma regra única/dupla + alerta saúde)
```

### 2. Máquina de estados de alocação, projeção e reconciliação (Santander AA)

```mermaid
stateDiagram-v2
    [*] --> PendingEstimado: "PENDING (billId=null) Santander AA"
    PendingEstimado --> AlocadoMesAtual: "tx_date BRT dia <= 8 (max com card_open_month)"
    PendingEstimado --> AlocadoProximoMes: "tx_date BRT dia >= 9 (max com card_open_month)"

    [*] --> ProjecaoAntecipada: "Dia 9-10 BRT ou card_open_month < current_cycle_month"
    ProjecaoAntecipada --> ProjecaoAntecipada: "Novo sync ou /bills fecha (dedup 3 camadas evita duplicata)"
    ProjecaoAntecipada --> LancamentoOficial: "Parcela real chega com billId >= prev_cycle_month (promocao in-place preserva revisao)"

    AlocadoMesAtual --> LancamentoOficial: "billId oficial chega (corrige invoice_date se fronteira; preserva revisao)"
    AlocadoProximoMes --> LancamentoOficial: "billId oficial chega (corrige invoice_date se fronteira; preserva revisao)"

    [*] --> DescartadoHistorico: "bill_month < prev_cycle_month OU inedita em prev_cycle_month"

    note right of LancamentoOficial
        E07-INV-3: category_name, suggested_category,
        review_status e reviewed_at NUNCA sobrescritos.
    end note

    note right of DescartadoHistorico
        E07-OQ-2 anti-backfill:
        evita pendencias orfas invisiveis em /revisao.
    end note
```

## Invariants and decisions

### AD-1 — Alocação de `PENDING` Santander AA pelo corte real do dia 8 em BRT e Itaú Azul intocado
- **Binds:** `compute_santander_pending_invoice_month()` e `_sync_single_card()` em `src/app/services/sync_service.py` (`E07-S1`).
- **Prevents:** Alocação errônea de compras dos dias 9 e 10 do Santander AA na fatura que está fechando, viradas prematuras causadas por UTC à noite (`23:30 BRT = 02:30 UTC`) e regressão no Itaú Azul.
- **Rule:** Para `card_key == "santander_aa"` e `billId is None`, converter `tx_date` para `BRT (UTC-3)`: `day <= 8` → `YYYY-MM` da compra; `day >= 9` → `add_one_month(YYYY-MM)`; aplicar `max(card_open_month, tx_cycle_month)`. Quando `raw_tx.get("date")` for ausente/inválido, usar `card_open_month`. Manter `itau_azul` estritamente em `billForecastDate >= card_open_month` (fallback `card_open_month`) sem projeção artificial.
- **Why:** Sustenta `E07-FR-01`, `E07-INV-5` e `E07-KR-1`.

### AD-2 — Janela de reconciliação `prev_cycle_month` com prevalência de `billId` oficial e anti-backfill (`E07-OQ-2`)
- **Binds:** `_sync_single_card()` em `src/app/services/sync_service.py` (`E07-S1`).
- **Prevents:** Descarte prematuro da fatura recém-fechada nos dias 11–13 (`skipped_historical`), perda de promoção in-place de projeções Santander, divergência de `invoice_date` em compras de fronteira e criação de pendências órfãs invisíveis em `/revisao` (cujo filtro `_pending_cycle_filter()` exige `invoice_date >= current_cycle_month`).
- **Rule:** Com `prev_cycle_month = subtract_one_month(current_cycle_month)`: (a) `bill_month < prev_cycle_month` → `skipped_historical += 1; continue`; (b) `bill_month == prev_cycle_month` → reconciliar `existing_tx` (atualizando `invoice_date` oficial e metadados sem tocar na revisão) ou promover projeção correspondente in-place (`_find_matching_projection`), e **descartar como `skipped_historical`** qualquer transação inédita que não corresponda a registro nem projeção já existentes; (c) `bill_month >= current_cycle_month` → prevalece `bill_invoice_date` no upsert/promoção/inserção `pendente`. Nunca violar `E07-INV-3`.
- **Why:** Fecha definitivamente `E07-OQ-2`, cumpre `E07-FR-02`, preserva 100% da suíte existente em `tests/services/test_sync_service.py` e sustenta `E07-KR-1`.

### AD-3 — Projeção antecipada Santander AA, deduplicação forte em 3 camadas e herança sem `external_id IS NULL`
- **Binds:** `_sync_single_card()`, `_find_previous_confirmed_installment()` e helpers de projeção em `src/app/services/sync_service.py` (`E07-S1`).
- **Prevents:** Lacuna de parcelas recorrentes nos dias 9–10 e em atrasos de `/bills` (11–13), dupla projeção quando `/bills` finalmente chega após uma projeção antecipada, e quebra de herança de categoria/confirmação quando o `external_id` muda de `PENDING` para `POSTED`.
- **Rule:** Além da projeção padrão pós-`/bills` (`card_open_month >= current_cycle_month`), executar projeção antecipada a partir de parcelas elegíveis no PostgreSQL (`card_key="santander_aa"`, `source in PLUGGY_SOURCES`, `1 <= installment < total_installments`, `amount_cents > 0`, `review_status != "ignorada"`) para: (a) `current_cycle_month` quando `card_open_month < current_cycle_month`, e (b) `next_cycle_month` quando `ref_date.day in (9, 10)` e `card_open_month < next_cycle_month`. Proteger toda criação de projeção com deduplicação em 3 camadas (1: `projection_key`; 2: parcela real 1-para-1 no mês-alvo; 3: projeção existente 1-para-1 no mês-alvo). Em `_find_previous_confirmed_installment`, remover `Transaction.external_id.is_(None)`, manter retorno imediato `None` se `by_ext` existir com status `!= "confirmada"`, e priorizar o mês imediatamente anterior (`prev_invoice_month`) no fallback.
- **Why:** Sustenta `E07-FR-03`, `E07-FR-04`, `E07-INV-3` e `E07-KR-1` (`0` duplicidades).

### AD-4 — Visão dupla unificada nos dias 9 e 10 BRT com cascata determinística `<= 3.500` chars e selo em `/revisao`
- **Binds:** `intel_service.py`, `notify_service.py`, `report_service.py`, `run_cron.py`, `schemas/review.py`, `api/reviews.py` e `api/web_shell.py` (`E07-S2`).
- **Prevents:** Regressão nos dias `1–8` e `11–31`, divergência entre relatório agendado e sob demanda, falhas HTTP `414 URI Too Long` no CallMeBot, truncamento bruto no meio de linha e duplicação da regra de ciclo no JavaScript de `/revisao`.
- **Rule:** Estender `get_current_month_spent`/`calculate_burn_rate_velocity` com `target_cycle_month: Optional[str] = None` (retrocompatível, mantendo centavos assinados sem `abs()`). Centralizar o despacho de formatação em `generate_burn_rate_report()` usando `is_dual_cycle_window(ref_date)` (`day in (9, 10)` em BRT): preserva `format_telegram_message` byte-a-byte nos demais dias e usa `format_dual_cycle_report` nos dias 9–10 seguindo exatamente a cascata N0→N1→N2→N3 de [EXPERIENCE.md](../ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md) até `len(build_callmebot_url(user, text)) <= 3500` (nunca descartando totais, meta diária nem alertas Open Finance). Em `GET /api/reviews/pending`, adicionar `current_cycle_month` e `invoice_month` (aditivos) e renderizar `dd/mm · Fat. YYYY-MM` + `.pill-next-invoice` (`Próx. fatura`) em `/revisao` sem dados no SSR.
- **Why:** Sustenta `E07-FR-05`, `E07-FR-06`, `E07-FR-07`, `E07-INV-2`, `E07-INV-5` e `E07-KR-2`.

### AD-5 — Saúde dos itens Pluggy read-only sem migração Alembic (`E07-OQ-1`) e silêncio absoluto do `:30`
- **Binds:** `pluggy_client.py`, `sync_service.py`, `report_service.py` e `run_cron.py` (`E07-S3`).
- **Prevents:** Cegueira operacional para consentimentos expirados (`E05-OQ-2`), migração Alembic desnecessária, estado em memória perdido em restart de container, chamadas redundantes a `/items` no cron e spam horário no `:30`.
- **Rule:** Implementar `PluggyClient.fetch_item(item_id)` + `PluggyItemHealth` + `evaluate_item_health()` (alerta em `LOGIN_ERROR`/`WAITING_USER_INPUT`/`OUTDATED`/`CONSENT_EXPIRED`/status fora de `{UPDATED, UPDATING}`, `executionStatus` de erro, `lastUpdatedAt` ausente ou `stale_hours > 24.0`). Em `run_sync_and_reconcile`, coletar saúde com degradação graciosa (nunca derruba o sync), emitir `pluggy_item_health` seguro e expor `summary.item_health`. Em `run_jobs()` (07h/22h), reaproveitar `summary.item_health` diretamente; em `POST /api/reports/telegram`, chamar `fetch_cards_health(timeout=5.0, max_retries=0)` em paralelo com degradação graciosa para `[]`. Proibir estritamente envio ao Telegram em `run_hourly_sync()` (`--sync-only`). Não criar migração Alembic.
- **Why:** Fecha definitivamente `E07-OQ-1`, cumpre `E07-FR-08`, `E07-FR-09`, `E07-INV-4` e `E07-KR-3`.

### AD-6 — Higiene estrita de logs HTTP (`httpx`/`httpcore` em `WARNING`) e eliminação de query string em erros CallMeBot
- **Binds:** `src/app/core/logging.py`, `src/app/main.py`, `src/scripts/run_cron.py`, `src/app/services/notify_service.py`, `src/app/services/pluggy_client.py` e `src/app/services/sync_service.py` (`E07-S3`).
- **Prevents:** Vazamento de `CALLMEBOT_USER`, `itemId`, `PLUGGY_CLIENT_SECRET`, `WEBHOOK_API_KEY`, `DATABASE_URL` e texto/valores do relatório financeiro nos logs do Railway (tanto em sucesso `INFO` quanto em exceções HTTP).
- **Rule:** Rebaixar `httpx` e `httpcore` para `WARNING` via `configure_third_party_loggers()` na inicialização de `main.py` (módulo + `lifespan`) e `run_cron.py`. Corrigir `send_telegram_message()` para nunca logar a query string (`user=` / `text=`) da URL do CallMeBot em `RequestError`/`HTTPStatusError`. Incluir `pluggy_item_id_santander` e `pluggy_item_id_itau` nos segredos redigidos em `sync_service.py` e `fetch_item()`.
- **Why:** Cumpre `E07-FR-10`, `E07-INV-1`, `E07-KR-4` e `AGENTS.md`.

### AD-7 — Retrocompatibilidade total de assinaturas públicas e contratos de testes existentes
- **Binds:** Todos os módulos modificados em `E07-S1`, `E07-S2` e `E07-S3`.
- **Prevents:** Regressões em `tests/api/test_reports.py`, `tests/api/test_reviews.py`, `tests/services/test_intel_service.py`, `tests/services/test_notify_service.py`, `tests/services/test_sync_service.py` e `tests/scripts/test_run_cron.py`.
- **Rule:** Todos os novos parâmetros em funções existentes (`_sync_single_card`, `_find_previous_confirmed_installment`, `get_current_month_spent`, `calculate_burn_rate_velocity`, `format_telegram_message`, `build_and_send_burn_rate_report`) têm valores padrão retrocompatíveis; campos novos em `PendingReviewsResponse`/`PendingTransactionItem` e chaves novas em `PluggySyncSummary.to_log_line()` são estritamente aditivos (anexados ao final do log line); `run_cron.run_jobs()` mantém invocação a `send_telegram_message` no namespace do módulo.
- **Why:** Sustenta `E07-INV-5` e mantém a suíte inteira verde com risco mínimo de integração.

## Security, telemetry and verification plan

### Matriz de segurança

| Superfície | Risco mitigado | Proteção aplicada | Verificação automatizada obrigatória |
| --- | --- | --- | --- |
| **Logs HTTP `httpx`/`httpcore`** | Exposição de `CALLMEBOT_USER`, texto do relatório financeiro e `itemId` em `INFO` | `configure_third_party_loggers()` em `main.py` e `run_cron.py` (`WARNING`) | Teste valida `logging.getLogger("httpx").level == logging.WARNING` e `logging.getLogger("httpcore").level == logging.WARNING` após importar `main` e `run_cron`. |
| **Exceções de `send_telegram_message`** | Vazamento de `user=` e `text=` (relatório financeiro completo) em erro de rede / HTTP 4xx/5xx | Log registra apenas endpoint base `https://api.callmebot.com/text.php` + status HTTP, nunca a query string | Teste com `RequestError` e `HTTPStatusError` contendo `CALLMEBOT_USER` e `"Saldo Restante"` na URL valida ausência de ambos no `caplog`. |
| **Chamadas `GET /items/{itemId}` e log `pluggy_item_health`** | Exposição de `itemId`, `PLUGGY_CLIENT_SECRET` ou `apiKey` | `fetch_item()` redige `item_id` em `safe_path`/erros; `pluggy_item_health` loga apenas `card=<card_key>` (nunca `itemId`) | Teste simulando erro `500`/timeout em `GET /items/{itemId}` contendo `itemId` e `secret` na mensagem valida `[REDACTED]` e ausência do `itemId` no `caplog`. |
| **Mensagem Telegram com alerta de saúde** | Exposição de `itemId`, `card_key` técnico ou códigos crus | `format_health_alert_block()` usa exclusivamente `Santander AA` / `Itaú Azul` e microcopy PT-BR de `EXPERIENCE.md` | Teste valida ausência de `item-santander`, `santander_aa`, `LOGIN_ERROR` e `CALLMEBOT_USER` no texto da mensagem. |
| **SSR de `/revisao` e `GET /api/reviews/pending`** | Exposição de dados financeiros no HTML público | `/revisao` SSR continua sem transações/faturas embutidas; `GET /api/reviews/pending` segue protegido por `verify_webhook_api_key` | Testes existentes e novos validam HTML SSR sem `Fat. 202` de dados do banco e `401`/`403` sem `X-API-Key`. |

### Catálogo de telemetria estruturada (`E07-M1` a `E07-M4`)

| Sinal | Onde emite | Formato exato (sem segredos nem valores individuais) |
| --- | --- | --- |
| **`E07-M1` — `pluggy_sync_summary`** | `sync_service.py` / `run_cron.py` | `pluggy_sync_summary status=<ok\|partial\|error> cards=<int> inserted_pending=<int> projected_confirmed=<int> projected_pending=<int> reconciled=<int> skipped_payments=<int> skipped_phantoms=<int> skipped_historical=<int> projected_early=<int> invoice_date_corrected=<int>[ telegram=<ok\|error>]` |
| **`E07-M1` — `cycle_reconciliation`** | `intel_service.py` | `cycle_reconciliation cycle=<YYYY-MM> santander_confirmed_cents=<int> santander_projected_cents=<int> itau_confirmed_cents=<int> pending_count=<int> pending_cents=<int>` *(emitido 2x nos dias 9–10: ciclo atual + próximo)* |
| **`E07-M2` — `telegram_report_dispatch`** | `report_service.py` / `run_cron.py` | `telegram_report_dispatch mode=<single\|dual> cycles=<YYYY-MM[,YYYY-MM]> compaction_level=<0..3> compacted=<true\|false> encoded_len=<int> alerts_count=<int> status=<ok\|error>` |
| **`E07-M3` — `pluggy_item_health`** | `sync_service.py` | `pluggy_item_health card=<santander_aa\|itau_azul> status=<STATUS> execution_status=<EXEC\|none> stale_hours=<float\|none> alert=<true\|false>` |
| **`E07-M4` — Higiene HTTP** | `main.py` / `run_cron.py` | Ausência de linhas `INFO` de `httpx`/`httpcore` e ausência de `CALLMEBOT_USER`/`itemId`/texto do relatório em todos os logs |

### Plano de verificação automatizada (`pytest tests/`)

Comando padrão (conforme `AGENTS.md`):
```bash
WEBHOOK_API_KEY=test CALLMEBOT_USER=test PLUGGY_CLIENT_ID=test PLUGGY_CLIENT_SECRET=test PLUGGY_ITEM_ID_SANTANDER=test PLUGGY_ITEM_ID_ITAU=test pytest tests/
```

1. **Testes da fatia `E07-S1` (`tests/services/test_sync_service.py`):**
   - **Corte real dia 8 BRT Santander AA (`E07-FR-01`):**
     - Compra `PENDING` em `2026-12-08 23:30 BRT` (`2026-12-09T02:30:00Z`) com `card_open_month="2026-12"` → alocada em `2026-12`.
     - Compra `PENDING` em `2026-12-09 00:15 BRT` (`2026-12-09T03:15:00Z`) com `card_open_month="2026-12"` → alocada em `2027-01` (valida também virada de ano!).
     - Compra `PENDING` com data antiga (`2026-11-05`) quando `card_open_month="2026-12"` → respeita piso `2026-12`.
     - **Itaú Azul intocado:** compra `PENDING` em `09/12` com `billForecastDate="2026-12-10"` continua alocada em `2026-12` (não aplica corte do dia 8 do Santander).
   - **Verdade oficial `billId` & janela `prev_cycle_month` + anti-backfill (`E07-FR-02`, `E07-OQ-2`):**
     - Nos dias 11–13 (`reference_date=date(2026, 12, 12)`, `current_cycle_month="2027-01"`, `prev_cycle_month="2026-12"`):
       - Transação existente confirmada (`external_id` igual) que estava em `2027-01` recebe `billId` oficial de `2026-12` → `invoice_date` corrigido para `2026-12-10`, `invoice_date_corrected == 1`, preservando 100% `category_name`, `suggested_category`, `review_status` e `reviewed_at` (`E07-INV-3`).
       - Projeção Santander `2/6` em `2026-12` recebe parcela real com `billId` de `2026-12` → promovida in-place preservando decisão revisada (`is_projected=False`, `source="pluggy"`).
       - Transação **inédita** de `2026-12` (`prev_cycle_month`) → **não** inserida como `pendente`, contabilizada em `skipped_historical += 1`.
       - Fatura mais antiga (`2026-11 < prev_cycle_month`) → estritamente descartada como `skipped_historical`.
     - Transação de fronteira (`08/12 23:50 BRT`) inicialmente alocada em `2026-12` que fecha oficialmente em `billId` de `2027-01` → `invoice_date` corrigido automaticamente para `2027-01` preservando revisão.
   - **Projeção antecipada & deduplicação em 3 camadas (`E07-FR-03`):**
     - No dia `09/12` BRT (`reference_date=date(2026, 12, 9)`), com `card_open_month="2026-12"`, parcela `2/6` em `2026-12` gera projeção antecipada `3/6` em `2027-01` (herdando `confirmada` se `2/6` confirmada; nascendo `pendente` se `2/6` pendente; **não** projetada se `2/6` `ignorada` ou se `amount_cents < 0`).
     - No dia `11/12` BRT (`reference_date=date(2026, 12, 11)`, `current_cycle_month="2027-01"`), com `/bills` atrasado (`card_open_month="2026-12"`), projeta imediatamente `2027-01` a partir das parcelas de `2026-12` no DB.
     - **Idempotência pós-`/bills`:** quando `/bills` de `2026-12` finalmente chega no dia `13/12` com novo `prev_tx_id`, a Camada 3 reconhece a projeção antecipada já criada em `2027-01` → **zero duplicatas** (`count == 1`).
     - **Duas compras gêmeas do mesmo lojista no mesmo valor:** pareamento 1-para-1 projeta exatamente 2 parcelas (não colapsa em 1) e depois não cria a 3ª.
   - **Fix de herança em `_find_previous_confirmed_installment` (`E07-FR-04`):**
     - Parcela `1/6` confirmada no DB com `external_id="uuid-pending"` (não nulo!) → `/bills` fecha trazendo `prev_tx_id="uuid-posted"` → projeção `2/6` localiza `1/6` via fallback sem `external_id IS NULL` e herda `category_name` + `review_status="confirmada"`.
     - Parcela `1/6` com mesmo `external_id` marcada como `ignorada` → projeção `2/6` nasce `pendente` (não auto-confirmada).

2. **Testes da fatia `E07-S2` (`tests/services/test_intel_service.py`, `tests/services/test_notify_service.py`, `tests/api/test_reviews.py`, `tests/api/test_reports.py`, `tests/scripts/test_run_cron.py`):**
   - **`intel_service.py`:** `calculate_burn_rate_velocity(session, reference_date=date(2026, 12, 9), target_cycle_month="2027-01")` retorna `days_remaining == 32`, soma apenas `confirmada` de `2027-01` (incluindo projeções antecipadas + estornos negativos `< 0` sem `abs()`), emite `cycle_reconciliation cycle=2027-01`, e no dia `10/12` retorna `days_remaining == 31` para `2027-01` e `0` para `2026-12`.
   - **`notify_service.py`:**
     - `is_dual_cycle_window`: `True` apenas para dias `9` e `10`; `False` para `1–8` e `11–31`.
     - `format_telegram_message` sem alertas preserva byte-a-byte o formato dos dias `1–8` e `11–31`.
     - `format_dual_cycle_report`: testa Cenários A (dia 9 normal + virada `Dez/2026 → Jan/2027` + estorno negativo), B (dia 10 `fecha hoje` + atual estourada + 2 alertas saúde), C (próxima fatura zerada `R$ 0,00`), e D (cascata forçada N0 → N1 → N2 → N3 com `max_url_len` reduzido, comprovando `len(build_callmebot_url(user, text)) <= max_url_len`, zero corte no meio de linha e preservação integral do bloco `⚠️ *Sincronização Open Finance:*`).
   - **`report_service.py` & `run_cron.py`:**
     - Nos dias `9` e `10` BRT, tanto `run_jobs()` quanto `build_and_send_burn_rate_report()` enviam **1 única mensagem** em modo `dual` e registram `telegram_report_dispatch mode=dual cycles=2026-12,2027-01 ... status=ok`.
     - Nos dias `1–8` e `11–31` BRT, enviam modo `single` com formato original.
   - **`/revisao` e `GET /api/reviews/pending` (`tests/api/test_reviews.py`):**
     - `GET /api/reviews/pending` retorna `current_cycle_month` (`YYYY-MM`) e `invoice_month` em cada item.
     - `GET /revisao` inclui `.pill-next-invoice`, `Fat.`, `Próx. fatura`, `Entra na próxima fatura` no JS/CSS, mantendo **zero** transações ou faturas do DB embutidas no HTML SSR e zero alteração em `/transacoes`/`/limites`.

3. **Testes da fatia `E07-S3` (`tests/services/test_pluggy_client.py`, `tests/services/test_sync_service.py`, `tests/services/test_notify_service.py`, `tests/scripts/test_run_cron.py`, `tests/api/test_reports.py`):**
   - **`pluggy_client.py`:**
     - `fetch_item(item_id)` retorna JSON do item em `200 OK` e mascara `item_id` (`[REDACTED]`) em erro HTTP `500`/timeout.
     - `evaluate_item_health()`: testa todos os estados (`UPDATED` recente → saudável; `UPDATING` recente → saudável; `LOGIN_ERROR` / `WAITING_USER_INPUT` / `CONSENT_EXPIRED` → `auth_error`; `OUTDATED` / `ERROR` / `lastUpdatedAt=None` → `unavailable`; `UPDATED` com `lastUpdatedAt` de `25h` atrás → `stale` com `stale_hours >= 25.0`; `23.9h` atrás → saudável).
   - **`sync_service.py`:**
     - Atualiza `_mock_basic_accounts` em `tests/services/test_sync_service.py` com mocks saudáveis de `GET /items/item-santander` e `GET /items/item-itau`.
     - Valida emissão de `pluggy_item_health card=santander_aa ... alert=false` sem `itemId` no `caplog`.
     - Valida degradação graciosa: se `GET /items/item-santander` falhar com `503`/timeout, o sync de `/accounts`, `/bills` e `/v2/transactions` completa normalmente com `status=ok` e warning sanitizado sem `itemId`.
     - Valida `fetch_cards_health()` paralelo retornando alertas em sucesso e degradando para `[]` em timeout/falha sem levantar exceção.
   - **Alertas no Telegram e silêncio do `:30` (`test_run_cron.py` / `test_reports.py`):**
     - Em `run_jobs()` com Santander `stale` (`36h`) e Itaú `LOGIN_ERROR`: mensagem inclui `⚠️ *Sincronização Open Finance:*` com as microcopys exatas no rodapé, sem chamar `/items` duas vezes e sem `itemId`.
     - Em `build_and_send_burn_rate_report()` (sob demanda): inclui alerta retornado por `fetch_cards_health()` e continua enviando normalmente se `fetch_cards_health()` degradar.
     - Em `run_hourly_sync()` (`--sync-only`) mesmo com ambos os cartões em `LOGIN_ERROR` / `> 24h`: registra `pluggy_item_health ... alert=true` e **nunca** chama `send_telegram_message` (`E07-INV-4`).
   - **Higiene de logs HTTP (`E07-FR-10`, `E07-INV-1`):**
     - Teste unitário confirma `logging.getLogger("httpx").level == logging.WARNING` e `logging.getLogger("httpcore").level == logging.WARNING` após inicializar `src.app.main` e `src.scripts.run_cron`.
     - Teste de erro em `send_telegram_message` confirma ausência total de `CALLMEBOT_USER` e de qualquer trecho do texto do relatório (`"Saldo"`, `"450,00"`) nos logs.

## Spine impact and deferred

### Fronteiras com épicos futuros
- **`E05-OQ-1` (Webhook Apple Wallet / iOS Shortcuts):** Permanece estacionado e isolado (`source="webhook"` nunca entra em `sync_service`, `/revisao`, `/transacoes` ou `intel_service`).
- **Mudança futura de janela de fechamento ou novos cartões:** O corte real do dia 8 BRT está isolado em `compute_santander_pending_invoice_month()` e a janela de visão dupla em `is_dual_cycle_window()` — caso os cartões mudem de dia de corte no futuro, basta ajustar constantes nesses dois pontos únicos.

### Impactos em documentos pais e contexto do repositório
- **[AGENTS.md](../../../AGENTS.md):** Após o merge das 3 stories do `E07`, atualizar a seção *Conventions* e *Known pitfalls* para documentar:
  - Corte real do dia 8 em BRT para `PENDING` do Santander AA (com prevalência do `billId` oficial e janela de reconciliação `prev_cycle_month` com anti-backfill).
  - Projeção antecipada de parcelas recorrentes do Santander AA (dias 9–10 e atraso de `/bills`) com deduplicação em 3 camadas.
  - Visão dupla empilhada no Telegram nos dias 9 e 10 BRT (`<= 3.500` chars URL-encoded) + selo `Fat. YYYY-MM` / `Próx. fatura` em `/revisao`.
  - Monitoramento `GET /items/{itemId}` (`pluggy_item_health`) + rebaixamento obrigatório de `httpx`/`httpcore` para `WARNING` via `src/app/core/logging.py`.
- **PRD pai (`prd-v1.md`) e Iniciativa (`initiative-rel-gastos-organizze.md`):** Sincronização conforme *Changes to the parent* do [Epic PRD E07](../prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md).

### Decisões delegadas ao `bmad-build` (nível de implementação)
- Extração de helpers privados internos dentro de `sync_service.py` (ex.: `_project_installment_if_missing`, `_run_early_projections`) e dentro de `notify_service.py` (ex.: `_render_dual_cycle_text(level)`), desde que respeitem rigorosamente todas as assinaturas públicas, ordem de deduplicação, microcopy e teto `MAX_CALLMEBOT_URL_LEN = 3500`.
- Reutilização ou compartilhamento do pequeno helper `_format_invoice_month()` entre `src/app/api/reviews.py` e `src/app/api/transactions.py` sem introduzir acoplamento entre routers.

## Open questions

- **Resolvida neste design (`E07-OQ-1` — Leitura da saúde Pluggy no disparo sob demanda `POST /api/reports/telegram`):** Fechada em `AD-5` via consulta rápida read-only `fetch_cards_health(timeout=5.0, max_retries=0)` em paralelo com degradação graciosa para `[]`, garantindo **zero migração Alembic**, dado sempre fresco em tempo real após reconexão do usuário e resiliência a restart de container — enquanto `run_jobs()` (07h/22h BRT) reaproveita diretamente `sync_summary.item_health` sem chamar `/items` duas vezes.
- **Resolvida neste design (`E07-OQ-2` — Regra anti-backfill para itens inéditos em `prev_cycle_month` nos dias 11–13):** Fechada em `AD-2`: quando `bill_month == prev_cycle_month`, transações existentes por `external_id` têm `invoice_date` reconciliado (preservando revisão) e projeções Santander correspondentes são promovidas in-place; transações **inéditas** de `prev_cycle_month` **não** são inseridas como `pendente` (evitando pendências órfãs invisíveis em `/revisao`) e são contabilizadas em `skipped_historical`.
- **Encerramento formal (`E07-OQ-3`):** `E05-OQ-2` (alerta proativo Open Finance) e `E06-OQ-1` (visão dupla nos dias 9 e 10) são integralmente cobertos e encerrados por este design. Permanece estacionado fora do corte apenas `E05-OQ-1` (Apple Wallet / iOS Shortcuts).
