---
id: 3
type: story
title: "Monitoramento proativo de saúde Pluggy, alerta no Telegram e higiene de logs HTTP"
parent: epic-virada-ciclo-e-resiliencia-pluggy
covers: [R10, R11, R12, R13, R14]
after: [2]
refined: true
hitl: false
risk: medium
---

# Monitoramento proativo de saúde Pluggy, alerta no Telegram e higiene de logs HTTP

## Description

Esta story fecha o Épico 7 entregando observabilidade proativa dos conectores Open Finance no Meu Pluggy (`GET /items/{itemId}`) sem nenhuma migração Alembic (`AD-5`), acoplando o bloco conciso de alerta de sincronização no rodapé do Telegram construído na Story 2 (exclusivamente em 07h/22h BRT e `POST /api/reports/telegram`, mantendo silêncio absoluto no job `:30` `--sync-only`) e endurecendo definitivamente a higiene de logs HTTP (`AD-6`) — rebaixando `httpx`/`httpcore` para `WARNING` em `main.py` e `run_cron.py`, removendo a query string (`user=`/`text=`) dos logs de erro do CallMeBot e incluindo os `itemId` na redação defensiva.

## Requirements

1. **Leitura resiliente de `GET /items/{itemId}`, classificação de saúde e telemetria `pluggy_item_health`** (R10, R13 / E07-FR-08, E07-M3, AD-5, AD-6)
   **Given** os conectores `Santander AA` e `Itaú Azul` no Meu Pluggy podem responder via `GET /items/{itemId}` com: (a) `status = "UPDATED"` ou `"UPDATING"` e `lastUpdatedAt` há `23.9h`; (b) `status` ou `executionStatus` em erro de login/consentimento (`LOGIN_ERROR`, `WAITING_USER_INPUT`, `USER_INPUT_TIMEOUT`, `CONSENT_EXPIRED`, `INVALID_CREDENTIALS`, `ACCOUNT_LOCKED`); (c) `status = "OUTDATED"`/`"ERROR"` ou `lastUpdatedAt` ausente/inválido; (d) `status = "UPDATED"` com `lastUpdatedAt` há `25h` (`> 24.0h` em UTC); ou (e) erro HTTP `500`/timeout de rede contendo o `itemId` e `PLUGGY_CLIENT_SECRET` na exceção
   **When** `PluggyClient.fetch_item()`, `evaluate_item_health()` e `sync_service.run_sync_and_reconcile()` executam
   **Then** `evaluate_item_health()` classifica deterministicamente com precedência `(1) auth_error → (2) status/executionStatus não saudável (unavailable) → (3) lastUpdatedAt ausente/inválido (unavailable) → (4) stale_hours > 24.0 (stale) → (5) saudável (is_alert=False, alert_reason=None)`
   **And** em sucesso, `run_sync_and_reconcile()` anexa o snapshot em `summary.item_health` e registra o evento estruturado seguro `pluggy_item_health card=<santander_aa|itau_azul> status=<STATUS> execution_status=<EXEC|none> stale_hours=<float|none> alert=<true|false>` sem jamais expor `itemId` ou credenciais
   **And** em falha (cenário e), `fetch_item()` mascara `item_id` (`/items/[REDACTED]`) e segredos, `run_sync_and_reconcile()` registra warning sanitizado e **prossegue normalmente** com `fetch_credit_accounts`, `fetch_bills` e `fetch_transactions` sem derrubar o sync (e `_mock_basic_accounts` em `tests/services/test_sync_service.py` é atualizado com mocks saudáveis de `GET /items/item-santander` e `GET /items/item-itau`).

2. **Aviso conciso de saúde Open Finance no rodapé do Telegram (07h/22h e sob demanda; nunca no `:30`)** (R10, R11, R13 / E07-FR-08, E07-FR-09, E07-M3, AD-5)
   **Given** `Santander AA` está há `36h` sem atualizar (`stale`) e/ou `Itaú Azul` está em `LOGIN_ERROR` (`auth_error`) — ou um cartão está em `OUTDATED`/`unavailable` — tanto em dia comum (`1–8` ou `11–31` BRT, visão única) quanto nos dias `9–10` BRT (visão dupla, inclusive sob compactação Nível 1/2/3)
   **When** executam: (a) o ciclo completo `run_cron.run_jobs()` (07h/22h BRT); (b) o disparo sob demanda `report_service.build_and_send_burn_rate_report()` (`POST /api/reports/telegram`, usando `fetch_cards_health(timeout=5.0, max_retries=0)` em paralelo com degradação graciosa para `[]`); e (c) o job horário silencioso `run_cron.run_hourly_sync()` (`--sync-only` no minuto `:30`)
   **Then** em (a), `run_jobs()` reaproveita `sync_summary.item_health` **sem** chamar `GET /items/{itemId}` uma segunda vez e anexa no rodapé do Telegram o bloco `⚠️ *Sincronização Open Finance:*` com ordem fixa `Santander AA` → `Itaú Azul` e microcopy exata de `EXPERIENCE.md` (`erro de conexão/consentimento (reconecte no Meu Pluggy).` | `há <H>h sem atualizar (abra o Meu Pluggy).` | `sincronização indisponível (verifique no Meu Pluggy).`), sem `itemId`, sem `card_key` técnico e sem códigos crus (`LOGIN_ERROR`), preservado integralmente em todos os níveis de compactação e com `alerts_count` refletido em `telegram_report_dispatch`
   **And** em (b), `build_and_send_burn_rate_report()` consulta `fetch_cards_health()` (emitindo `pluggy_item_health`), inclui os alertas no rodapé quando houver e, se `fetch_cards_health()` falhar ou estourar timeout de 5s, degrada graciosamente para `[]` enviando o relatório financeiro normalmente
   **And** em (c) (`run_hourly_sync()` / `--sync-only`), mesmo com ambos os cartões degradados (`alert=true`), o sistema registra `pluggy_item_health` e `hourly_sync_run` e **nunca** calcula burn-rate nem invoca `send_telegram_message` (`E07-INV-4`).

3. **Higiene estrita de logs HTTP (`httpx`/`httpcore` em `WARNING`) na web e no CRON** (R12, R14 / E07-FR-10, E07-M4, AD-6)
   **Given** o helper centralizado `configure_third_party_loggers(level=logging.WARNING)` é implementado em `src/app/core/logging.py`
   **When** a aplicação FastAPI (`src/app/main.py`, tanto no import de módulo quanto na abertura do `lifespan`) ou o agendador CRON (`src/scripts/run_cron.py`, logo após `logging.basicConfig(...)`) são inicializados
   **Then** `logging.getLogger("httpx").level == logging.WARNING` e `logging.getLogger("httpcore").level == logging.WARNING` em ambos os pontos de entrada
   **And** chamadas bem-sucedidas via `httpx` para o CallMeBot e para a API Meu Pluggy não emitem nenhuma linha `INFO` expondo `CALLMEBOT_USER`, `itemId`, chaves ou o texto do relatório financeiro (`E07-INV-1`).

4. **Eliminação de query string em erros do CallMeBot e redação de `itemId` em exceções** (R12, R14 / E07-FR-10, E07-M4, AD-6)
   **Given** `notify_service.send_telegram_message()` falha com `httpx.RequestError` (ex.: timeout/DNS) ou `httpx.HTTPStatusError` (ex.: HTTP `500`/`414`), cuja URL original contém `user=<CALLMEBOT_USER>` e `text=<relatório com "Saldo Restante" e "450,00">`, e `sync_service._runtime_secrets()` protege erros de sincronização
   **When** as exceções são capturadas e registradas nos logs (`caplog`)
   **Then** `send_telegram_message()` registra exclusivamente o endpoint base sem query string (`https://api.callmebot.com/text.php`) e o código HTTP / tipo do erro — garantindo 0 ocorrências de `CALLMEBOT_USER`, `user=`, `text=` ou qualquer trecho/valor do relatório financeiro nos logs (`E07-INV-1`, `E07-KR-4`)
   **And** `sync_service._runtime_secrets()` inclui `pluggy_item_id_santander` e `pluggy_item_id_itau` além dos demais segredos, garantindo que `redact_secrets()` substitua qualquer ocorrência por `[REDACTED]`.

5. **Validação integrada ponta a ponta da suíte `pytest tests/` sem regressões** (R10, R11, R12, R13, R14 / E07-M3, E07-M4, AD-7)
   **Given** todas as alterações das Stories 7.1, 7.2 e 7.3 estão integradas no repositório sem nenhuma migração Alembic
   **When** a suíte completa `pytest tests/` executa com variáveis dummy conforme `AGENTS.md` (incluindo os novos testes em `test_pluggy_client.py`, `test_sync_service.py`, `test_notify_service.py`, `test_run_cron.py` e `test_reports.py`)
   **Then** 100% dos testes passam sem falhas nem regressões nos contratos de E05/E06 (`/revisao`, `/transacoes`, `/limites`, `/api/reports/telegram`, `/api/webhooks/transactions`, `sync_service`, `intel_service`, `notify_service`, `run_cron`)
   **And** os testes anti-vazamento comprovam explicitamente `httpx`/`httpcore` em `WARNING`, zero exposição de `CALLMEBOT_USER`, `itemId`, segredos Pluggy e texto do relatório em logs de sucesso e erro.

## Boundaries

- Must not change: zero migração Alembic (`9b7d2e4c1a80` intocado, `AD-5`); silêncio absoluto do job horário `:30` (`--sync-only`, `E07-INV-4`); nenhuma nova variável de ambiente obrigatória em `src/app/core/config.py`; `_report_lock` (`HTTP 409`) em `src/app/api/reports.py`; preservação byte-a-byte do relatório único nos dias `1–8` e `11–31` quando todos os cartões estiverem saudáveis; `env >> /etc/environment` em `entrypoint.sh`; isolamento de `source="webhook"`.
- Fora desta story: persistência de tabela de saúde no PostgreSQL (`E07-OQ-1` fechada em `AD-5` via `fetch_cards_health` read-only); alertas por e-mail/push/webhook ou reconexão automática no Pluggy; reativação do webhook Apple Wallet (`E05-OQ-1`, estacionado).

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/tickets/epic-virada-ciclo-e-resiliencia-pluggy/epic-virada-ciclo-e-resiliencia-pluggy.md
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md, section Requirements (E07-FR-08..10), Rules, edge cases and failure modes and Instrumentation (E07-M3, E07-M4)
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#key-flows
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#state-patterns
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md#voice-and-tone
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-virada-ciclo-e-resiliencia-pluggy/arch-epic-virada-ciclo-e-resiliencia-pluggy.md, section Story seam contracts (E07-S3), Data schema and migrations, Invariants and decisions (AD-5, AD-6, AD-7) and Security, telemetry and verification plan

## Notes

- Decision herdada do épico (2026-12-11): `E07-OQ-1` fechada em `AD-5` — `POST /api/reports/telegram` usa `fetch_cards_health(timeout=5.0, max_retries=0)` em paralelo com degradação graciosa para `[]` (sem tabela extra nem migração Alembic), enquanto `run_cron.run_jobs()` reaproveita diretamente `sync_summary.item_health`.
- Nota de pós-merge (`arch-epic-virada-ciclo-e-resiliencia-pluggy.md`, seção *Spine impact and deferred*): após concluir `E07-S1`, `E07-S2` e `E07-S3`, atualizar `AGENTS.md` (Conventions e Known pitfalls) refletindo corte real dia 8 BRT Santander AA, reconciliação `prev_cycle_month`, projeção antecipada, visão dupla dias 9–10, saúde Pluggy (`GET /items/{itemId}`) e `httpx`/`httpcore` em `WARNING`.
