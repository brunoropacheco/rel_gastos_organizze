---
type: story
title: "Página Web de Configuração de Limites Mensais"
sources: []
companions: []
after: []
refined: true
hitl: false
risk: low
---

# Página Web de Configuração de Limites Mensais

## Description

Cria uma página web responsiva servida pelo FastAPI em `GET /limites` e endpoints REST em `/api/limits` (`GET` para consulta e `PUT` protegido por `WEBHOOK_API_KEY` para atualização em lote das 17 categorias de `FALLBACK_LIMITS`), com cálculo dinâmico da soma total em tempo real no navegador e documentação atualizada no `README.md`.

## Requirements

1. **Carregar limites com banco vazio (`GET /api/limits`)**
   **Given** tabela `Limits` sem registros
   **When** uma requisição `GET /api/limits` é executada
   **Then** retorna `200 OK` com as 17 categorias de `FALLBACK_LIMITS` em centavos e `total_cents` igual à soma (`1753000` centavos / R$ 17.530,00)

2. **Carregar limites personalizados mesclados com fallback (`GET /api/limits`)**
   **Given** tabela `Limits` possui valores personalizados (ex.: `casa=300000`)
   **When** uma requisição `GET /api/limits` é executada
   **Then** retorna `200 OK` mesclando valores do banco sobre `FALLBACK_LIMITS` com `total_cents` atualizado

3. **Edição em tempo real na interface (`GET /limites`)**
   **Given** usuário acessa a página `/limites`
   **When** altera o campo de uma categoria na UI
   **Then** a soma total exibida atualiza instantaneamente sem requisição ao servidor

4. **Salvar limites autenticado (`PUT /api/limits`)**
   **Given** header `X-API-Key` válido e payload JSON com limites válidos (`limit_cents >= 0`) para categorias existentes
   **When** `PUT /api/limits` é chamado
   **Then** faz upsert na tabela `Limits`, comita a sessão e retorna `200 OK` com `status: "success"`, `limits` e `total_cents`

5. **Rejeitar autenticação inválida ou payload inválido (`PUT /api/limits`)**
   **Given** header `X-API-Key` ausente/inválido ou categoria desconhecida / `limit_cents < 0`
   **When** `PUT /api/limits` é chamado
   **Then** retorna `401`/`403` para erro de autenticação e `422` para erro de validação sem alterar o banco

## Constraints

- Manter exclusivamente as 17 categorias definidas em `FALLBACK_LIMITS` (`src/app/services/intel_service.py`); valores armazenados em centavos (`int >= 0`) e exibidos em Reais (`R$`).
- Proteger `PUT /api/limits` com `verify_webhook_api_key` sem hardcodar credenciais.
- Docstrings em Português, `snake_case` para funções/variáveis e `PascalCase` para classes/schemas.

## Boundaries

- Must not change: schema da tabela `Limits`, migrações Alembic e dependências externas sem aprovação explícita.
- Não permitir criação ou exclusão de categorias pela UI ou pela API.

## References

- context — _bmad-output/project-context.md
