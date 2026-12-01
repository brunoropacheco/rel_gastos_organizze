---
title: "Prototype Plan — Validação da API do Meu Pluggy (Cartão Santander)"
template: prototype-plan
version: 1.3.0
status: final
created: "2026-12-01"
updated: "2026-12-01"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md
  - src/app/services/organizze.py
  - src/app/services/sync_service.py
  - src/app/services/intel_service.py
  - src/app/core/utils.py
  - AGENTS.md
---

# Prototype Plan — Validação da API do Meu Pluggy (Cartão Santander)

## Ask and goal

- **O que construir:** Um script Python descartável e somente leitura (`scripts/spike_pluggy.py`) que autentica na API pessoal do **Meu Pluggy**, consulta o cartão Santander já conectado, busca faturas (`/bills`) e transações (`/transactions`) e imprime um diagnóstico estruturado no terminal destacando faturas, transações da fatura atual (incluindo `PENDING`/`billId = null`) e compras parceladas (`creditCardMetadata`).
- **Pergunta que precisa responder:** A API do Meu Pluggy entrega os lançamentos da **fatura atual** do cartão Santander separando corretamente as **compras parceladas** (parcela atual, total de parcelas, valor da parcela e vínculo com a fatura) de forma fiel ao extrato real do banco?
- **Critério para descartar a ideia (definido antes do teste):** Descartar a migração para o Meu Pluggy se o retorno do Santander **não conseguir separar as parcelas** (ex.: omitir `installmentNumber`/`totalInstallments`, retornar o valor cheio da compra em vez da parcela na fatura atual) ou **não permitir isolar de forma confiável os lançamentos pertencentes à fatura atual**.

## Timebox

- 1 a 2 horas no total (gerar credenciais no Dashboard da Pluggy + rodar o script + conferir a soma e parcelas contra a fatura atual no app do Santander).
- Se o tempo acabar sem resposta conclusiva sobre parcelas ou fatura atual, parar o spike e registrar o bloqueio em Outcome antes de investir mais esforço.

## Where to build

- Repositório atual (`/workspaces/rel_gastos_organizze`), branch `dev`, como script isolado em `scripts/spike_pluggy.py` (sem modificar `src/app/`, `alembic/` ou o banco PostgreSQL).
- `scripts/spike_pluggy.py` é descartável e pode ser removido ou mantido fora de `src/app/` após o veredito.

## Platform and technology

- Python >= 3.12 com `httpx` (já instalado via `pyproject.toml`), lendo `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET` e `PLUGGY_ITEM_ID` via variáveis de ambiente / `.env` (sem hardcodar credenciais, conforme [AGENTS.md](../../../AGENTS.md)).
- Endpoints da API Pluggy (`https://api.pluggy.ai`):
  1. `POST /auth` (`clientId`, `clientSecret`) → obtém `apiKey`.
  2. `GET /accounts?itemId={itemId}&type=CREDIT` → identifica o `accountId` do cartão Santander.
  3. `GET /bills?accountId={accountId}` → lista faturas (`id`, `dueDate`, `totalAmount`).
  4. `GET /transactions?accountId={accountId}` (com paginação e janela de datas) → inspeciona `date`, `description`, `amount`, `status`, `category` e `creditCardMetadata` (`billId`, `installmentNumber`, `totalInstallments`, `totalAmount`).

## Existing ground truth

- Hoje o projeto sincroniza faturas via [organizze.py](../../../src/app/services/organizze.py) (`/credit_cards/{id}/invoices`, janela -90d/+60d) e concilia em [sync_service.py](../../../src/app/services/sync_service.py), gravando `invoice_date`, `installment` e `total_installments`.
- O burn-rate em [intel_service.py](../../../src/app/services/intel_service.py) agrupa transações pelo mês de `invoice_date` (fechamento no dia 10) e contabiliza `qtde_parcelado` e `qtde_ultima_parcela`.
- Na API Pluggy, transações recentes (`status: "PENDING"`) costumam vir com `creditCardMetadata.billId = null` até entrarem na fatura — o protótipo precisa evidenciar explicitamente como o Santander trata esses lançamentos na fatura aberta atual.

## Validation

- Executado pelo próprio Bruno contra a conta real do Santander no Meu Pluggy, checando no output do script:
  1. Lista de faturas retornadas em `/bills` com `id`, `dueDate` e `totalAmount` (identificando se a fatura atual aberta aparece em `/bills` ou apenas via `billId = null` / `PENDING`).
  2. Lista de compras parceladas com `installmentNumber`, `totalInstallments`, `amount` da parcela vs. `totalAmount` e `billId` associado.
  3. Total somado dos lançamentos da fatura atual comparado manualmente com o valor exibido no app do Santander.
  4. Amostra de `category` e `description` retornadas (informativo para o desenho futuro, sem ser bloqueador neste spike).
  5. Nenhuma credencial (`clientSecret`, `apiKey`) exibida nos logs ou no terminal.

## Decisions

- Rodar o teste direto na branch `dev` como script isolado em vez de abrir nova branch, mantendo `src/app/` e o banco intocados (decisão do Bruno).
- Credenciais Pluggy trafegam exclusivamente por variáveis de ambiente / `.env` (`PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID`).

## Build

Este é um protótipo descartável para ser construído de forma autônoma com `bmad-build-auto` assim que o plano for aprovado, parando o mínimo possível.

- **O que pode pular / simplificar:** banco de dados PostgreSQL, migrações Alembic, deduplicação real com Apple Wallet, mapeamento das 17 categorias, disparo no Telegram/CallMeBot e suporte ao cartão Itaú Azul.
- **Saída esperada do script:** resumo legível no terminal (contas de crédito encontradas, tabela de faturas `/bills`, lançamentos agrupados por fatura + grupo separado para `billId = null` / `PENDING`, destaque dedicado para todas as compras parceladas e aviso claro de sinais positivos/negativos) + opção `--dump-json` para salvar retorno bruto localmente (fora do Git) se necessário para inspeção.
- **Profundidade de review:** `none` (protótipo descartável de leitura em CLI).
