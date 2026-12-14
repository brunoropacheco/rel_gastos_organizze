---
ticket: story-pagina-limites-mensais
type: feature
status: done
baseline_revision: "b83cd4eb096dd27f1382de698b92cd1d6fdc9eed"
title: 'Página Web de Configuração de Limites Mensais'
created: '2026-11-17'
context:
  - '{project-root}/_bmad-output/project-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Atualmente os limites mensais por categoria na tabela `Limits` (`CategoryLimit`) não possuem interface para visualização ou edição, exigindo manipulação direta no banco PostgreSQL do Railway ou dependendo apenas do dicionário estático `FALLBACK_LIMITS`.

**Approach:** Criar uma página web responsiva servida pelo FastAPI em `GET /limites` e endpoints REST em `/api/limits` (`GET` para consulta e `PUT` protegido por `WEBHOOK_API_KEY` para atualização em lote das 17 categorias existentes), com cálculo dinâmico da soma total em tempo real no navegador e atualização da documentação no `README.md`.

## Boundaries & Constraints

**Always:**
- Manter apenas as 17 categorias pré-existentes definidas em `FALLBACK_LIMITS` (`src/app/services/intel_service.py`), mesclando os valores salvos na tabela `Limits` sobre o fallback padrão.
- Armazenar valores no banco em centavos (`limit_cents: int >= 0`) e exibir/editar na interface web em Reais (`R$`, formato numérico com duas casas decimais), convertendo para centavos no envio/salvamento.
- Exigir autenticação via `verify_webhook_api_key` (header `X-API-Key` validado contra `WEBHOOK_API_KEY`) no endpoint de salvamento (`PUT /api/limits`), informada pelo usuário em um campo de chave/senha na página `/limites`.
- Atualizar a soma total na página instantaneamente conforme o usuário altera qualquer valor de categoria antes de salvar.
- Incluir docstrings em Português em todas as novas funções, classes e rotas criadas, seguindo `snake_case` para funções/variáveis e `PascalCase` para classes/schemas.
- Atualizar o `README.md` documentando a página `/limites`, os endpoints `/api/limits` e o uso no ambiente do Railway.

**Ask First:**
- Qualquer alteração no schema da tabela `Limits` ou criação de novas migrações Alembic.
- Adição de novas dependências externas no `pyproject.toml` ou `Dockerfile`.

**Never:**
- Permitir criar ou excluir categorias pela interface ou pela API (apenas atualizar os valores das 17 categorias existentes).
- Hardcodar credenciais ou chaves de API no código-fonte ou no HTML servido.
- Aceitar limites negativos (`limit_cents < 0`).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Carregar limites com banco vazio (`GET /api/limits`) | Tabela `Limits` sem registros | Retorna `200 OK` com as 17 categorias de `FALLBACK_LIMITS` em centavos e `total_cents` igual à soma (R$ 17.530,00 / `1753000` centavos) | Se ocorrer erro de leitura no banco, aplica fallback e registra log |
| Carregar limites com valores personalizados (`GET /api/limits`) | Tabela `Limits` possui `casa=300000` | Retorna `200 OK` com as 17 categorias onde `casa` vale `300000` e as demais usam `FALLBACK_LIMITS`, mais `total_cents` atualizado | N/A |
| Edição em tempo real na página (`GET /limites`) | Usuário altera o campo de uma categoria na UI (ex.: `viagem` de `2600.00` para `3000.00`) | Soma total exibida no final da página atualiza imediatamente (+R$ 400,00) sem requisição ao servidor | Campos vazios ou texto inválido durante a digitação contam como `R$ 0,00` na soma visual |
| Salvar limites com chave válida (`PUT /api/limits`) | Header `X-API-Key` válido e JSON `{"limits": {"casa": 300000, ...}}` | Faz upsert na tabela `Limits`, comita a sessão e retorna `200 OK` com `status: "success"`, `limits` e `total_cents` atualizados; UI exibe confirmação | Rollback da sessão em caso de erro de banco e retorno `500` |
| Salvar limites com chave inválida ou ausente (`PUT /api/limits`) | Header `X-API-Key` incorreto ou omitido | Não altera o banco; UI mantém os valores digitados na tela e exibe mensagem de erro de autenticação | Retorna `401 Unauthorized` ou `403 Forbidden` |
| Categoria desconhecida ou valor negativo (`PUT /api/limits`) | JSON contendo categoria fora de `FALLBACK_LIMITS` ou `limit_cents < 0` | Rejeita a atualização sem alterar o banco | Retorna `422 Unprocessable Entity` detalhando a validação |

</frozen-after-approval>

## Code Map

- `src/app/models/limit.py` -- Modelo SQLModel `CategoryLimit` existente (tabela `Limits`).
- `src/app/services/intel_service.py` -- Contém `FALLBACK_LIMITS` (as 17 categorias oficiais) e funções de leitura assíncrona; receberá funções síncronas/auxiliares para leitura e atualização (upsert) dos limites.
- `src/app/schemas/limit.py` -- Novo arquivo com schemas Pydantic para payload de atualização (`LimitsUpdatePayload`) e resposta (`LimitsResponse`).
- `src/app/api/limits.py` -- Novo router FastAPI com `GET /api/limits`, `PUT /api/limits` (protegido por `verify_webhook_api_key`) e `GET /limites` (`HTMLResponse` com a página web interativa).
- `src/app/main.py` -- Registro do novo router de limites na aplicação FastAPI.
- `tests/api/test_limits.py` -- Novos testes automatizados cobrindo `GET /limites`, `GET /api/limits` e `PUT /api/limits` (sucesso, autenticação, upsert e validações).
- `README.md` -- Documentação atualizada com instruções da página `/limites` no Railway e localmente.

## Tasks & Acceptance

**Execution:**
- [x] `src/app/schemas/limit.py` -- Criar schemas Pydantic `LimitsUpdateRequest` (validando `limit_cents >= 0` e apenas categorias presentes em `FALLBACK_LIMITS`) e `LimitsResponse` (`status`, `limits`, `total_cents`) com docstrings em Português -- Garante contrato de entrada/saída tipado e seguro.
- [x] `src/app/services/intel_service.py` -- Adicionar funções `get_monthly_limits_sync(session: Session) -> Dict[str, int]` e `upsert_monthly_limits_sync(session: Session, new_limits: Dict[str, int]) -> Dict[str, int]` reutilizando `FALLBACK_LIMITS` -- Permite que as rotas síncronas do FastAPI (`get_session`) consultem e persistam limites no PostgreSQL mantendo a ordem e o fallback das 17 categorias.
- [x] `src/app/api/limits.py` -- Implementar endpoints `GET /api/limits`, `PUT /api/limits` (com `Depends(verify_webhook_api_key)`) e `GET /limites` (retornando `HTMLResponse` com formulário das 17 categorias, cálculo de soma em tempo real via JavaScript, campo para `WEBHOOK_API_KEY` e botão Salvar com feedback visual) -- Entrega a API e a página web sem dependências extras no container do Railway.
- [x] `src/app/main.py` -- Incluir o router de `src/app/api/limits.py` na instância `app` do FastAPI -- Expõe `/limites` e `/api/limits` na aplicação.
- [x] `tests/api/test_limits.py` -- Criar testes unitários e de integração com `TestClient` e SQLite in-memory para todos os cenários da matriz de I/O (carregamento inicial, upsert no banco, erro 401/403 sem chave válida, erro 422 para categoria inexistente ou valor negativo e renderização de `/limites`) -- Garante qualidade e prevenção de regressões.
- [x] `README.md` -- Atualizar a documentação (Arquitetura, Estrutura do Projeto, Deploy no Railway e nova seção "Configurando Limites Mensais (/limites)") -- Atende ao requisito explícito do usuário de documentar o uso no Railway.

**Acceptance Criteria:**
- Given a aplicação rodando no Railway ou localmente, when o usuário acessa `GET /limites` no navegador, then uma página web é exibida listando as 17 categorias com seus respectivos valores em Reais (`R$`) e a soma total atual no final.
- Given a página `/limites` aberta no navegador, when o usuário altera o valor de qualquer categoria, then o valor da soma total é recalculado e atualizado na tela instantaneamente antes mesmo de clicar em salvar.
- Given valores ajustados e a `WEBHOOK_API_KEY` preenchida na página `/limites`, when o usuário clica no botão "Salvar", then os valores são persistidos em centavos na tabela `Limits` do PostgreSQL e passam a ser retornados tanto em recarregamentos da página quanto no cálculo de burn rate (`get_monthly_limits`).
- Given uma tentativa de salvar limites com chave incorreta ou categoria inválida, when a requisição `PUT /api/limits` é enviada, then a API rejeita a operação com o código HTTP apropriado (`401`/`403` ou `422`) e o banco permanece inalterado.

## Spec Change Log

## Design Notes

A rota FastAPI padrão do projeto (`src/app/db/session.py:get_session`) utiliza `Session` síncrona do SQLModel (como em `src/app/api/webhooks.py`), enquanto o job `run_cron.py` utiliza `AsyncSession`. Adicionar helpers síncronos em `intel_service.py` mantém total compatibilidade com `get_session` nas rotas HTTP, enquanto os dados gravados na tabela `Limits` (`CategoryLimit`) são lidos normalmente pela função assíncrona `get_monthly_limits(session: AsyncSession)` durante o cron de burn rate.

## Verification

**Commands:**
- `pytest` -- expected: Todos os testes existentes e os novos testes em `tests/api/test_limits.py` passam com sucesso (exit code 0).
- `git status` -- expected: Apenas os arquivos previstos no Code Map modificados ou criados.

## Suggested Review Order

**Rotas da API e Página Web (`/limites` e `/api/limits`)**

- Ponto de entrada da página `/limites`, injetando os limites atuais no HTML.
  [`limits.py:420`](../../src/app/api/limits.py#L420)

- Endpoint `PUT /api/limits` autenticado via `verify_webhook_api_key` para persistir novos limites.
  [`limits.py:33`](../../src/app/api/limits.py#L33)

- Endpoint `GET /api/limits` que retorna as 17 categorias mescladas e a soma total.
  [`limits.py:17`](../../src/app/api/limits.py#L17)

- Cálculo dinâmico em tempo real da soma total (`recalculateTotal`) no navegador.
  [`limits.py:302`](../../src/app/api/limits.py#L302)

- Submissão assíncrona via `fetch` com header `X-API-Key` e feedback visual.
  [`limits.py:352`](../../src/app/api/limits.py#L352)

**Persistência e Lógica de Negócio**

- Upsert síncrono na tabela `Limits` mantendo fallback e transação atômica.
  [`intel_service.py:92`](../../src/app/services/intel_service.py#L92)

- Leitura síncrona mesclando registros do PostgreSQL sobre `FALLBACK_LIMITS`.
  [`intel_service.py:68`](../../src/app/services/intel_service.py#L68)

**Validação de Schemas e Registro**

- Validação estrita das 17 categorias existentes e limites em centavos (`mode="before"`).
  [`limit.py:18`](../../src/app/schemas/limit.py#L18)

- Registro do router de limites na aplicação FastAPI principal.
  [`main.py:23`](../../src/app/main.py#L23)

**Testes e Documentação**

- Suíte de testes cobrindo leitura, upsert, autenticação, validações e falhas de banco.
  [`test_limits.py:44`](../../tests/api/test_limits.py#L44)

- Documentação atualizada da página `/limites` e do deploy no Railway.
  [`README.md:149`](../../README.md#L149)
