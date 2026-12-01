<!-- bmad:context -->
<!-- Verified 2026-12-01 against 1e74eb8. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## rel_gastos_organizze

Backend em FastAPI que recebe gastos do Apple Wallet via webhook, sincroniza faturas da API v2 do Organizze em PostgreSQL, calcula burn-rate mensal com alertas no Telegram (CallMeBot) e serve a página web `/limites`. Stack ativa: Python >= 3.12, FastAPI, SQLModel, Alembic, PostgreSQL e httpx (`pyproject.toml`). Planejamento e árvore de tickets vivem em `_bmad-output/initiative-rel-gastos-organizze/` e `_bmad-output/backlog/`.

## Policy

- Nunca hardcode tokens, senhas ou chaves — leia `DATABASE_URL`, `TOKEN_ORGANIZZE`, `WEBHOOK_API_KEY` e `CALLMEBOT_USER` via `src/app/core/config.py` (`.env` / variáveis de ambiente) e nunca registre credenciais em logs.

## Where things are

- API FastAPI e rotas (`/health`, `/limites`, `/api/limits`, `/api/webhooks/transactions`): `src/app/main.py` e `src/app/api/`
- Rotina agendada (migrações → sync → burn-rate → Telegram): `src/scripts/run_cron.py`
- Dependências reais estão em `pyproject.toml`; ignore `requirements.txt` (vestigial do código legado).
- Não misture código novo em `legacy/` ou `migration/` — são arquivos históricos; todo código ativo vai em `src/app/` ou `src/scripts/`.

## Running and verifying

- Requer Python >= 3.12 (`pyproject.toml`); instale com `uv pip install -e ".[dev]"` ou `pip install -e ".[dev]"`.
- Sempre rode `pytest tests/`, nunca `pytest` puro — `test_organizze_api.py` na raiz executa `asyncio.run` contra a API real do Organizze ao ser importado.
- Sem `.env` local, forneça valores dummy ao testar (`WEBHOOK_API_KEY=test TOKEN_ORGANIZZE=test CALLMEBOT_USER=test pytest tests/`), pois `src/app/core/config.py` instancia `Settings()` no import.
- Produção e `run_cron.py` exigem PostgreSQL (`asyncpg` + `ssl=require`); SQLite é usado apenas em memória nos testes unitários.

## Conventions that differ from defaults

- Escreva docstrings em português detalhando argumentos e retorno em todas as funções; use `snake_case` em funções/variáveis e preserve o idioma (inglês ou português) já adotado no módulo.
- Armazene dinheiro apenas em centavos inteiros (`amount_cents`, `limit_cents`), nunca floats; despesas do Organizze vêm negativas e exigem `abs()` antes de somar ou gerar hash (`src/app/core/utils.py`).
- Normalize textos para comparação e deduplicação via `normalize_string` em `src/app/core/utils.py` (remove acentos, minúsculas, primeira palavra, espaços/hífens para `_`).
- Sincronize exclusivamente os cartões `1840776` (Santander AA) e `2423452` (Itaú Azul) — nunca inclua conta corrente ou PIX.
- Busque lançamentos do Organizze pelo endpoint `/credit_cards/{id}/invoices` (janela -90d/+60d) e calcule burn-rate pelo mês da `invoice_date` com fechamento no dia 10 (`src/app/services/intel_service.py`), nunca pela data da compra em `/transactions`.
- Descarte transações com `"ignorar"` em `notes` (case-insensitive) ou `"deb._autom._de_fatura"` em `description`; ao conciliar duplicatas em `src/app/services/sync_service.py`, preserve a descrição do webhook e atualize `invoice_date`, `category_name`, `credit_card_id` e parcelas.
- Mantenha os limites restritos às 17 categorias fixas de `FALLBACK_LIMITS` (`src/app/services/intel_service.py`), usadas como fallback quando ausentes na tabela `Limits`.
- Use `Session` síncrono (`src/app/db/session.py`) nas rotas FastAPI e em `sync_service`; use `AsyncSession` (`postgresql+asyncpg://`, depende de `greenlet`) em `intel_service` e `src/scripts/run_cron.py`.

## Known pitfalls

- Converta datetimes do Organizze para UTC timezone-aware (`OrganizzeTransaction._ensure_utc` em `src/app/schemas/organizze.py` e `normalize_date` em `src/app/core/utils.py`) — valores naive falham no PostgreSQL e quebram o hash de deduplicação.
- `valid_cards = [1840776, 2423452]` está definido tanto em `src/app/services/organizze.py` quanto em `src/app/services/sync_service.py` — altere ambos juntos.
- A API do Organizze não move parcelas futuras automaticamente entre faturas; qualquer lógica de parcelamento deve documentar que ajustes de parcelas exigem ação manual no app do Organizze.
- O cron no container (`Dockerfile`) depende de `env >> /etc/environment` em `entrypoint.sh` para enxergar variáveis do Railway — não remova essa linha ao editar o entrypoint.

<!-- /bmad:context -->
