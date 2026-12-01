---
title: 'Spike CLI de validação da API do Meu Pluggy (Cartão Santander)'
type: chore
ticket: ''
created: '2026-12-01'
status: built
baseline_revision: 'a908b87db3ee64be3083fffb233c318a489279d8'
route: full
route_source: auto
risk: low
review: none
review_source: pinned
lenses_ran: []
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/AGENTS.md'
  - '{project-root}/_bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md'
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** O projeto precisa validar com dados reais do cartão Santander conectado no Meu Pluggy se a API Pluggy devolve lançamentos da fatura atual separando corretamente compras parceladas (`installmentNumber`/`totalInstallments` e vínculo com `billId`/`dueDate`) antes de iniciar uma migração substituindo o Organizze.

**Approach:** Criar um script CLI descartável e somente leitura em `scripts/spike_pluggy.py` (Python >= 3.12 + `httpx`) que lê `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET` e `PLUGGY_ITEM_ID` de variáveis de ambiente ou `.env`, consulta `/auth`, `/accounts`, `/bills` e `/transactions` (paginado) na API Pluggy e imprime um relatório de diagnóstico focado em faturas, lançamentos `PENDING`/`billId = null` e compras parceladas, com opção `--dump-json`.

## Boundaries & Constraints

**Always:**
- Ler `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET` e `PLUGGY_ITEM_ID` exclusivamente de variáveis de ambiente ou arquivo `.env` local (carregado via stdlib, sem adicionar dependências ao `pyproject.toml`).
- Nunca hardcodar nem imprimir credenciais (`clientSecret`, `apiKey`) em stdout, stderr, logs ou no JSON exportado por `--dump-json`.
- Escrever docstrings em português detalhando argumentos e retorno em todas as funções e usar `snake_case` (conforme `AGENTS.md`).
- Paginar todas as páginas de `GET /transactions` (`page` / `totalPages`) para não perder transações da janela consultada.
- Deixar `src/app/`, `alembic/`, `pyproject.toml` e o banco PostgreSQL totalmente intocados.

**Never:**
- Alterar código de produção em `src/app/` ou `src/scripts/`.
- Criar tabelas, migrações Alembic ou gravar dados em PostgreSQL.
- Chamar a API real do Pluggy durante verificações automatizadas (testes/smoke checks devem usar mocks ou `--help` / validação de env ausente).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Credenciais ausentes | Falta `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET` ou `PLUGGY_ITEM_ID` no ambiente e no `.env` | Exibe mensagem clara listando exatamente quais variáveis faltam e sai com código != 0 | Exit code 1 sem stack trace e sem vazar segredos |
| Execução normal com faturas e parcelas | API retorna conta `CREDIT`, faturas em `/bills` e transações em `/transactions` (incluindo itens com `creditCardMetadata` parcelados e itens `PENDING`/`billId=null`) | Imprime: (1) contas de crédito, (2) tabela de `/bills` com `id`/`dueDate`/`totalAmount`, (3) resumo agrupado por `billId` + bloco separado para `billId=null`/`PENDING` com totais e indicação de sinais, (4) seção dedicada de compras parceladas (`installmentNumber`/`totalInstallments`, `amount` vs `totalAmount`, `billId`), (5) amostra de `category` e `description` | Erro HTTP da Pluggy exibe status + mensagem resumida sem imprimir `apiKey`/`clientSecret` |
| Flag `--dump-json <caminho>` | Usuário passa `--dump-json /tmp/pluggy_dump.json` | Salva JSON com `accounts`, `bills` e `transactions` no caminho especificado (sem `apiKey`/`clientSecret`) | Falha de escrita reporta erro amigável e sai com código != 0 |
| Paginação de `/transactions` | Endpoint retorna `totalPages > 1` | Busca todas as páginas sequencialmente e agrega todos os resultados | Propaga erro HTTP de forma limpa |

</intent-contract>

## Code Map

- `scripts/spike_pluggy.py` -- Novo script CLI descartável e autônomo (`python3 scripts/spike_pluggy.py` ou `uv run scripts/spike_pluggy.py`), contendo leitor simples de `.env` em stdlib, cliente `httpx` para API Pluggy (`POST /auth`, `GET /accounts`, `GET /bills`, `GET /transactions`), formatador do relatório de diagnóstico (faturas, `PENDING`/`billId=null`, parcelas, categorias) e CLI `argparse` com `--days` (padrão 90), `--account-id` (opcional) e `--dump-json` (opcional).
- `AGENTS.md` -- Regras do repositório (docstrings em português, sem hardcode/log de credenciais, Python >= 3.12).
- `_bmad-output/initiative-rel-gastos-organizze/prototype-plan-meu-pluggy-api/prototype-plan-meu-pluggy-api.md` -- Prototype Plan aprovado com os critérios de validação do Bruno.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/spike_pluggy.py` -- Criar o script CLI completo e somente leitura para autenticar na API Pluggy, listar contas `CREDIT` do `PLUGGY_ITEM_ID`, buscar `/bills` e todas as páginas de `/transactions`, imprimir o relatório de diagnóstico (faturas, grupo `PENDING`/`billId=null`, seção de compras parceladas, sinais de valores e amostra de categorias) e suportar `--days`, `--account-id` e `--dump-json`. -- Atende integralmente ao Prototype Plan sem tocar em `src/app/` nem adicionar dependências.

**Acceptance Criteria:**
- Given nenhuma variável Pluggy configurada, when executar `python3 scripts/spike_pluggy.py`, then o processo encerra com código 1 listando as variáveis obrigatórias ausentes sem traceback e sem exibir segredos.
- Given um cliente HTTP mockado simulando `/auth`, `/accounts`, `/bills` e `/transactions` paginado (com transações vinculadas a `billId`, transações `PENDING` com `billId=null` e compras parceladas com `creditCardMetadata`), when executar a função principal de diagnóstico com `--dump-json`, then o relatório exibe as contas, faturas, totais separados por fatura e `billId=null`, seção dedicada de parcelamentos (`installmentNumber`/`totalInstallments`, `amount` e `totalAmount`), e grava o JSON sem incluir `clientSecret` ou `apiKey`.
- Given execução de `python3 scripts/spike_pluggy.py --help`, then exibe uso claro das flags `--days`, `--account-id`, `--env-file` e `--dump-json` com código de saída 0.

## Implementation Notes

- Criado `scripts/spike_pluggy.py` (somente leitura, stdlib + `httpx`, sem novas dependências e sem alterar `src/`, `alembic/` ou `pyproject.toml`).
- Todas as funções seguem `snake_case` e docstrings em português com `Args:` e `Returns:` conforme `AGENTS.md`.
- Implementado cálculo monetário em centavos inteiros (`Decimal` → `amount_to_cents`), redação de segredos em erros HTTP (`redact_secrets`), paginação completa de `/bills` e `/transactions`, agrupamento por `billId` + bloco separado para `billId=null`/`PENDING`, alertas para parcelamentos suspeitos (`amount == totalAmount` ou padrão textual sem `creditCardMetadata`) e exportação `--dump-json` sem credenciais.

## Auto Run Result

- **Status:** built
- **Summary:** Implementado o script CLI descartável `scripts/spike_pluggy.py` para validar faturas (`/bills`), lançamentos `PENDING`/`billId=null` e compras parceladas (`creditCardMetadata`) na API pessoal do Meu Pluggy.
- **Files changed:**
  - `scripts/spike_pluggy.py` — Script CLI completo e autônomo para diagnóstico somente leitura da API Pluggy.
  - `_bmad-output/initiative-rel-gastos-organizze/plan-spike-meu-pluggy-api.md` — Registro do plano e resultado da execução autônoma.
- **Review:** none, no lenses launched (protótipo descartável conforme Prototype Plan).
- **Verification:**
  - `python3 scripts/spike_pluggy.py --help` → exit 0 com todas as flags (`--days`, `--account-id`, `--env-file`, `--dump-json`).
  - `env -u PLUGGY_CLIENT_ID -u PLUGGY_CLIENT_SECRET -u PLUGGY_ITEM_ID python3 scripts/spike_pluggy.py --env-file /dev/null` → exit 1 listando as 3 variáveis ausentes sem traceback.
  - Matrix Test Audit com `httpx.MockTransport` cobrindo todas as 4 linhas da matriz (credenciais ausentes, paginação `totalPages=2`, agrupamento `billId` + bloco `PENDING`/`billId=null`, parcelamentos `2/6`, categorias, `--dump-json` sem segredos, redação em HTTP 401 e erro de escrita) → `ALL_4_MATRIX_ROWS_VERIFIED_PASS`.
  - `git diff --name-only src/ alembic/ pyproject.toml` → vazio.
- **Residual risks:** Validação real contra a conta do Santander na API Pluggy aguarda execução pelo usuário com suas credenciais reais em `.env`.

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `python3 scripts/spike_pluggy.py --help` -- expected: código de saída 0 listando flags `--days`, `--account-id`, `--env-file`, `--dump-json`.
- `env -u PLUGGY_CLIENT_ID -u PLUGGY_CLIENT_SECRET -u PLUGGY_ITEM_ID python3 scripts/spike_pluggy.py --env-file /dev/null` -- expected: código de saída 1 listando as 3 variáveis ausentes sem traceback.
- Teste inline com `httpx.MockTransport` validando paginação, agrupamento por `billId`, bloco `billId=null`/`PENDING`, relatório de parcelas e `--dump-json` sem segredos -- expected: todas as asserções passam com código 0.
- `git diff --name-only src/ alembic/ pyproject.toml` -- expected: saída vazia (nenhum arquivo de produção alterado).
