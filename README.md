# Co-Piloto Financeiro — Relatório de Gastos de Cartão (Meu Pluggy)

Backend em **FastAPI** que automatiza o acompanhamento mensal dos gastos de cartão de crédito (**Santander AA** e **Itaú Azul**) integrando diretamente com a API pessoal do **Meu Pluggy**, persistindo dados em **PostgreSQL** e enviando resumos de **burn-rate** no **Telegram** (via [CallMeBot](https://www.callmebot.com/)).

Principais capacidades:

1. **Sincronização automática via Meu Pluggy:** busca faturas e transações dos cartões Santander AA (`santander_aa`) e Itaú Azul (`itau_azul`) de hora em hora (minuto `:30`, silenciosa) e nos ciclos completos das **07h e 22h BRT**.
2. **Regras específicas por banco e limpeza na ingestão:** descarta pagamentos de fatura e registros fantasmas, preserva compras (`+`) e estornos (`-`) em centavos inteiros assinados, projeta/promove parcelas recorrentes no Santander AA e aloca parcelas futuras por `billForecastDate` no Itaú Azul.
3. **Revisão mobile-first (`/revisao`):** fila de lançamentos pendentes com de-para automático para as **17 categorias fixas**, permitindo confirmar, reclassificar ou ignorar em lote no celular — além de disparar o relatório no Telegram sob demanda.
4. **Limites mensais (`/limites`):** página integrada no mesmo shell web para ajustar o orçamento das 17 categorias com soma total em tempo real.
5. **Burn-rate e alertas no Telegram:** calcula gasto líquido (abatendo estornos), saldo restante e meta diária apenas sobre transações `confirmada` do ciclo atual (fechamento dia 10 em BRT `UTC-3`), com envio agendado às 07h/22h BRT e sob demanda.

## Arquitetura

```mermaid
flowchart LR
    P[API Meu Pluggy] <-- "sync horário (:30) e 07h/22h BRT" --> C[run_cron.py]
    C --> DB[(PostgreSQL)]
    C -- "07h / 22h BRT" --> TG[Telegram / CallMeBot]

    W[Web Mobile /revisao e /limites] -- "X-API-Key" --> API[FastAPI]
    API --> DB
    API -- "POST /api/reports/telegram" --> TG
```

## Estrutura do Projeto

| Caminho | Descrição |
|---|---|
| `src/app/main.py` | Aplicação FastAPI (`/` → `/revisao`, `/health` e registro dos routers) |
| `src/app/api/` | Rotas web e API: `reviews.py` (`/revisao`, `/api/reviews/*`), `limits.py` (`/limites`, `/api/limits`), `reports.py` (`POST /api/reports/telegram`), `webhooks.py` (`/api/webhooks/transactions`) e `web_shell.py` (HTML/CSS/JS inline) |
| `src/app/core/` | Configurações via ambiente (`config.py`), autenticação `X-API-Key` (`security.py`) e utilitários (`utils.py`) |
| `src/app/db/`, `models/`, `schemas/` | Sessão síncrona SQLModel, modelos `Transaction` e `Limit` e schemas Pydantic |
| `src/app/services/` | Cliente Pluggy (`pluggy_client.py`), de-para estático (`pluggy_categories.py`), ingestão/projeção (`sync_service.py`), burn-rate (`intel_service.py`), Telegram (`notify_service.py`) e relatório sob demanda (`report_service.py`) |
| `src/scripts/run_cron.py` | Rotinas agendadas: ciclo completo (`07h/22h BRT`) e sincronização horária silenciosa (`--sync-only`) |
| `alembic/`, `alembic.ini` | Migrações do banco de dados PostgreSQL |
| `Dockerfile`, `entrypoint.sh` | Imagem de produção (FastAPI + `cron` no mesmo container) |
| `tests/` | Suíte de testes unitários e de API (`pytest`) |
| `migration/`, `legacy/` | Arquivos históricos do projeto (não usados no fluxo ativo) |

## Variáveis de Ambiente

Todas as credenciais são lidas exclusivamente via variáveis de ambiente (ou `.env` local) em `src/app/core/config.py`. Nenhum segredo é exibido em logs ou respostas HTTP.

| Variável | Obrigatória | Descrição |
|---|---|---|
| `DATABASE_URL` | Sim | URL do PostgreSQL. Prefixos `postgres://` são normalizados para `postgresql://` (e convertidos para `postgresql+asyncpg://` com `ssl=require` nas rotinas assíncronas). |
| `WEBHOOK_API_KEY` | Sim | Chave de acesso exigida no header `X-API-Key` em `/api/reviews/*`, `PUT /api/limits`, `POST /api/reports/telegram` e `/api/webhooks/transactions`. |
| `CALLMEBOT_USER` | Sim | Usuário/alias do CallMeBot para envio das mensagens no Telegram. |
| `PLUGGY_CLIENT_ID` | Sim | Client ID da API do Meu Pluggy (`POST /auth`). |
| `PLUGGY_CLIENT_SECRET` | Sim | Client Secret da API do Meu Pluggy. |
| `PLUGGY_ITEM_ID_SANTANDER` | Sim | `itemId` da conexão do cartão Santander AA no Meu Pluggy. |
| `PLUGGY_ITEM_ID_ITAU` | Sim | `itemId` da conexão do cartão Itaú Azul no Meu Pluggy. |
| `PLUGGY_ACCOUNT_ID_SANTANDER` | Não | Override explícito do `accountId` do Santander AA (quando vazio, resolve automaticamente). |
| `PLUGGY_ACCOUNT_ID_ITAU` | Não | Override explícito do `accountId` do Itaú Azul (quando vazio, resolve automaticamente). |
| `PLUGGY_API_BASE_URL` | Não | Base URL da API Meu Pluggy (padrão: `https://api.pluggy.ai`). |
| `PORT` | Não | Porta HTTP do servidor (o Railway define automaticamente; padrão: `8000`). |

## Deploy no Railway (PostgreSQL incluso)

O deploy de produção roda na branch `dev` a partir do `Dockerfile`.

1. No [Railway](https://railway.app), crie um **New Project → Deploy from GitHub repo** selecionando este repositório e a branch `dev`.
2. No mesmo projeto, adicione o banco em **+ New → Database → Add PostgreSQL**.
3. No serviço da API, abra **Variables** e configure:
   - `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`
   - `WEBHOOK_API_KEY`, `CALLMEBOT_USER`
   - `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID_SANTANDER`, `PLUGGY_ITEM_ID_ITAU`
   - *(Opcional)* `PLUGGY_ACCOUNT_ID_SANTANDER`, `PLUGGY_ACCOUNT_ID_ITAU`
4. Em **Settings → Networking**, gere o domínio público (**Generate Domain**).
5. No start, o container executa automaticamente as migrações antes de subir a API:

   ```sh
   alembic upgrade head && uvicorn src.app.main:app --host 0.0.0.0 --port ${PORT:-8000}
   ```

6. Valide em `curl https://<seu-dominio>.up.railway.app/health` → `{"status":"ok"}`.
7. Acesse `https://<seu-dominio>.up.railway.app/revisao` (ou `/`) no celular para revisar pendências, disparar relatórios no Telegram e alternar para `/limites`.

### Agendamento no Container (`cron`)

O `Dockerfile` configura três entradas no `cron` (horários em UTC):

| Expressão (UTC) | Horário BRT | Comando | Comportamento |
|---|---|---|---|
| `0 10 * * *` | `07:00 BRT` | `python -m src.scripts.run_cron` | Migrações → Sync Pluggy → Burn-rate → Envio no Telegram |
| `0 1 * * *` | `22:00 BRT` | `python -m src.scripts.run_cron` | Migrações → Sync Pluggy → Burn-rate → Envio no Telegram |
| `30 * * * *` | Minuto `:30` de cada hora | `python -m src.scripts.run_cron --sync-only` | Apenas sync Pluggy silencioso (novos itens entram como `pendente`; sem burn-rate e sem Telegram) |

O `entrypoint.sh` exporta as variáveis do ambiente para `/etc/environment` (`env >> /etc/environment`) para que os jobs do `cron` enxerguem as variáveis do Railway, e redireciona `/var/log/cron.log` para o stdout do container.

> Dica: se o app e o Postgres estiverem no mesmo projeto Railway, prefira a URL interna (`DATABASE_PRIVATE_URL`) para evitar custos de egress. Para conectar localmente ao banco do Railway, use a URL pública (`DATABASE_PUBLIC_URL`).

## Rodando Localmente

Requisitos: **Python >= 3.12** e um **PostgreSQL** acessível.

### 1. Clonar e instalar dependências

```sh
git clone https://github.com/brunoropacheco/rel_gastos_organizze.git
cd rel_gastos_organizze
python -m venv .venv && source .venv/bin/activate
uv pip install -e ".[dev]"        # ou: pip install -e ".[dev]"
```

> As dependências oficiais vivem em `pyproject.toml` (`requirements.txt` é vestigial do código legado).

### 2. Subir um PostgreSQL local

Opção A — Docker:

```sh
docker run -d --name copiloto-pg \
  -e POSTGRES_USER=user -e POSTGRES_PASSWORD=pass -e POSTGRES_DB=copiloto \
  -p 5432:5432 postgres:16
```

Opção B — usar o banco do Railway via `DATABASE_PUBLIC_URL` *(atenção: aponta para dados reais)*.

> Produção e `run_cron.py` exigem PostgreSQL (`asyncpg` + `ssl=require`). SQLite em memória é usado apenas na suíte de testes unitários.

### 3. Criar o `.env` na raiz

```env
DATABASE_URL=postgresql://user:pass@localhost:5432/copiloto
WEBHOOK_API_KEY=uma_chave_secreta_qualquer
CALLMEBOT_USER=seu_usuario_callmebot
PLUGGY_CLIENT_ID=seu_client_id_pluggy
PLUGGY_CLIENT_SECRET=seu_client_secret_pluggy
PLUGGY_ITEM_ID_SANTANDER=item_id_santander_aa
PLUGGY_ITEM_ID_ITAU=item_id_itau_azul
```

### 4. Aplicar migrações e iniciar a API

```sh
alembic upgrade head
uvicorn src.app.main:app --reload
```

- Raiz (redireciona para revisão): http://127.0.0.1:8000/
- Revisão de Gastos: http://127.0.0.1:8000/revisao
- Limites Mensais: http://127.0.0.1:8000/limites
- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

### 5. Executar rotinas manualmente

Ciclo completo (migrações + sync Pluggy + cálculo de burn-rate + envio Telegram):

```sh
python -m src.scripts.run_cron
```

Apenas sincronização horária do Meu Pluggy (sem Telegram):

```sh
python -m src.scripts.run_cron --sync-only
```

### 6. Rodar os testes

Com `.env` configurado:

```sh
pytest tests/
```

Sem `.env` local (fornecendo valores dummy, pois `Settings()` é validado no import):

```sh
WEBHOOK_API_KEY=test CALLMEBOT_USER=test PLUGGY_CLIENT_ID=test PLUGGY_CLIENT_SECRET=test PLUGGY_ITEM_ID_SANTANDER=test PLUGGY_ITEM_ID_ITAU=test pytest tests/
```

## Interface Web e APIs

### Revisão de Gastos (`/revisao`) e Relatório sob Demanda

- O HTML inicial de `/revisao` **não embute transações**; a fila é carregada via `GET /api/reviews/pending` autenticado com `X-API-Key` (com opção **"Lembrar neste aparelho"** em `localStorage`, compartilhada com `/limites`).
- Cada lançamento pendente exibe cartão, data, parcela (quando houver), valor em BRL (estornos negativos destacados em verde com badge `Estorno`), seletor das 17 categorias pré-preenchido pelo de-para e botão `Ignorar` / `Desfazer`.
- **Salvar tudo** envia as decisões em lote (`POST /api/reviews/batch`) de forma atômica e idempotente (`409 Conflict` se houver tentativa conflitante sobre item já revisado).
- O botão **Gerar relatório no Telegram** aciona `POST /api/reports/telegram` com trava contra duplo clique no navegador e `asyncio.Lock` no servidor (`409` em envio concorrente, `502` se o Telegram falhar).

```sh
# Listar fila pendente
curl http://127.0.0.1:8000/api/reviews/pending \
  -H "X-API-Key: $WEBHOOK_API_KEY"

# Confirmar/ignorar em lote
curl -X POST http://127.0.0.1:8000/api/reviews/batch \
  -H "X-API-Key: $WEBHOOK_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"decisions": [{"id": 42, "action": "confirm", "category_name": "viagem"}]}'

# Disparar relatório de burn-rate no Telegram sob demanda
curl -X POST http://127.0.0.1:8000/api/reports/telegram \
  -H "X-API-Key: $WEBHOOK_API_KEY"
```

### Limites Mensais (`/limites`)

- Exibe as **17 categorias fixas** carregadas da tabela `Limits` (com fallback automático para `FALLBACK_LIMITS`) e recalcula a soma total mensal em tempo real.
- Para salvar alterações via web ou API, informe a `WEBHOOK_API_KEY` no header `X-API-Key`:

```sh
# Consultar limites atuais e soma total (em centavos)
curl http://127.0.0.1:8000/api/limits

# Atualizar limites de uma ou mais categorias (em centavos)
curl -X PUT http://127.0.0.1:8000/api/limits \
  -H "X-API-Key: $WEBHOOK_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"limits": {"casa": 280000, "viagem": 300000}}'
```

### Webhook Apple Wallet (`/api/webhooks/transactions` — estacionado)

A rota `POST /api/webhooks/transactions` (protegida por `X-API-Key`) segue disponível sem remoção destrutiva, mas registros com `source="webhook"` permanecem isolados da fila de revisão e do cálculo de burn-rate enquanto o fluxo principal opera via Meu Pluggy.

## Regras de Negócio e Sincronização

1. **Escopo exclusivo de cartões:** apenas transações de crédito dos cartões **Santander AA** (`santander_aa`) e **Itaú Azul** (`itau_azul`) entram no pipeline; conta corrente, débito e PIX ficam de fora.
2. **Descarte automático na ingestão:** pagamentos de fatura (`PAGAMENTO DE FATURA`, `PAGAMENTO COM SALDO`, débito automático de fatura) e registros fantasmas do Santander (`billForecastDate` iniciando em `"0001"` e `billPostDate` nulo) são descartados antes da persistência.
3. **Aritmética assinada em centavos (sem `abs()`):** compras são persistidas como inteiros positivos (`> 0`) e estornos reais como inteiros negativos (`< 0`), abatendo o gasto da categoria e o total da fatura (a barra visual da categoria fica em `0%` quando o líquido é negativo).
4. **Parcelas assimétricas por banco:**
   - **Santander AA:** projeta automaticamente na fatura aberta parcelas recorrentes `N+1/T` a partir da última fatura fechada (herdando categoria e status confirmado da parcela anterior) e promove o registro in-place quando a parcela real chega no fechamento, sem duplicar.
   - **Itaú Azul:** aloca parcelas pendentes pela data de `billForecastDate`, mantendo meses futuros fora do ciclo atual e sem criar projeções artificiais.
5. **De-para estático, gate de revisão e imutabilidade:** categorias vindas do Pluggy passam por mapeamento estático puro para as 17 chaves fixas (fallback `"outros"`, sem aprendizado automático). Transações novas entram como `pendente` (fora do Telegram) com `suggested_category` imutável; re-syncs nunca sobrescrevem itens já `confirmada` ou `ignorada`.
6. **Ciclo dia 10 em BRT (`UTC-3`) e resiliência:** o fechamento do ciclo usa sempre horário de Brasília (`UTC-3`). Em falha temporária do Meu Pluggy no ciclo das 07h/22h, o banco é preservado intacto e o relatório segue com o último estado confirmado; erros são registrados com segredos redigidos (`[REDACTED]`).

## Contato

Dúvidas: brunoropacheco@gmail.com
