<!-- bmad:context -->
<!-- Verified 2026-12-10 against Epic 6 (epic-historico-transacoes). Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## rel_gastos_organizze

Backend em FastAPI que sincroniza faturas dos cartões Santander AA e Itaú Azul via API do Meu Pluggy em PostgreSQL, serve as telas mobile-first `/revisao`, `/transacoes` e `/limites`, calcula burn-rate mensal em BRT e envia alertas no Telegram (CallMeBot) em ciclos agendados e sob demanda. Stack ativa: Python >= 3.12, FastAPI, SQLModel, Alembic, PostgreSQL e httpx (`pyproject.toml`). Planejamento e árvore de tickets vivem em `_bmad-output/initiative-rel-gastos-organizze/` e `_bmad-output/backlog/`.

## Policy

- Nunca hardcode tokens, senhas ou chaves — leia `DATABASE_URL`, `WEBHOOK_API_KEY`, `CALLMEBOT_USER` e `PLUGGY_*` via `src/app/core/config.py` (`.env` / variáveis de ambiente) e nunca registre credenciais em logs ou respostas HTTP (use `redact_secrets` de `src/app/services/pluggy_client.py`).

## Where things are

- API FastAPI e rotas (`/`, `/health`, `/revisao`, `/transacoes`, `/limites`, `/api/limits`, `/api/reviews/*`, `/api/transactions`, `/api/transactions/{transaction_id}`, `/api/reports/telegram`, `/api/webhooks/transactions`): `src/app/main.py` e `src/app/api/`
- Ingestão Meu Pluggy, mapeamento de categorias, burn-rate, notificações e relatório sob demanda: `src/app/services/`
- Rotinas agendadas (ciclo completo 07h/22h BRT e sync horário silencioso `--sync-only` no minuto `:30`): `src/scripts/run_cron.py` e `Dockerfile`
- Dependências reais estão em `pyproject.toml`; ignore `requirements.txt` (vestigial do código legado).
- Não misture código novo em `legacy/` ou `migration/` — são arquivos históricos; todo código ativo vai em `src/app/` ou `src/scripts/`.

## Running and verifying

- Requer Python >= 3.12 (`pyproject.toml`); instale com `uv pip install -e ".[dev]"` ou `pip install -e ".[dev]"`.
- Sem `.env` local, forneça valores dummy ao rodar `pytest tests/` (`WEBHOOK_API_KEY=test CALLMEBOT_USER=test PLUGGY_CLIENT_ID=test PLUGGY_CLIENT_SECRET=test PLUGGY_ITEM_ID_SANTANDER=test PLUGGY_ITEM_ID_ITAU=test pytest tests/`), pois `src/app/core/config.py` instancia `Settings()` no import.
- Produção e `run_cron.py` exigem PostgreSQL (`asyncpg` + `ssl=require`); SQLite é usado apenas em memória nos testes unitários.

## Conventions that differ from defaults

- Escreva docstrings em português detalhando argumentos e retorno em todas as funções; use `snake_case` em funções/variáveis e preserve o idioma (inglês ou português) já adotado no módulo.
- Armazene e some dinheiro apenas em centavos inteiros assinados (`amount_cents`, `limit_cents`), nunca floats e nunca aplique `abs()` no burn-rate ou na barra de categoria — compras são positivas (`> 0`) e estornos são negativos (`< 0`) abatendo a categoria e o total (`src/app/services/intel_service.py`, `src/app/services/notify_service.py`).
- Sincronize exclusivamente os cartões `santander_aa` (Santander AA) e `itau_azul` (Itaú Azul) via Meu Pluggy (`src/app/services/sync_service.py`); nunca inclua conta corrente, débito ou PIX, e mantenha registros `source="webhook"` isolados da fila de revisão e do burn-rate.
- Calcule o ciclo de fatura com fechamento no dia 10 em BRT (`UTC-3`), nunca `UTC.date()`, somando apenas transações Pluggy/projetadas com `review_status == "confirmada"`; novas transações nascem `pendente` com `suggested_category` imutável, re-syncs nunca sobrescrevem itens `confirmada` ou `ignorada`, e edições retroativas manuais ocorrem exclusivamente via `PATCH /api/transactions/{transaction_id}` (`/transacoes`, preservando `suggested_category` e `409 Conflict` em `POST /api/reviews/batch`).
- Aplique de-para estático puro de `pluggy_category` para as 17 chaves exatas de `FALLBACK_LIMITS` (`src/app/services/pluggy_categories.py`, fallback `"outros"`), sem regras por estabelecimento nem aprendizado automático.
- Proteja `/api/reviews/*`, `/api/transactions`, `/api/transactions/{transaction_id}`, `PUT /api/limits`, `POST /api/reports/telegram` e `/api/webhooks/transactions` com `verify_webhook_api_key` (`X-API-Key` em `src/app/core/security.py`); nunca embuta transações no SSR de `/revisao` nem de `/transacoes` (`src/app/api/web_shell.py`).
- Use `Session` síncrono (`src/app/db/session.py`) nas rotas FastAPI e em `sync_service`; use `AsyncSession` (`build_async_db_url` em `src/app/services/report_service.py`, depende de `greenlet`) em `intel_service`, `report_service` e `src/scripts/run_cron.py`.

## Known pitfalls

- O cron no container (`Dockerfile`) depende de `env >> /etc/environment` em `entrypoint.sh` para enxergar variáveis do Railway — não remova essa linha ao editar o entrypoint.
- Parcelas têm regras assimétricas por banco em `src/app/services/sync_service.py`: apenas `santander_aa` projeta parcelas recorrentes `N+1/T` a partir da última fatura fechada e promove in-place no fechamento; `itau_azul` aloca por `billForecastDate` sem projeção artificial.
- Em `src/app/api/reports.py`, `_report_lock` (`asyncio.Lock`) impede envios simultâneos no mesmo processo (`HTTP 409`); mantenha o lock e a redação de segredos ao mexer no disparo sob demanda.
- O job horário (`python -m src.scripts.run_cron --sync-only`) roda no minuto `:30` apenas para ingestão silenciosa e nunca deve disparar Telegram (exclusivo dos ciclos 07h/22h BRT e de `POST /api/reports/telegram`).

<!-- /bmad:context -->
