---
type: prd
title: PRD - Co-Piloto Financeiro Organizze
status: draft
created: 2026-06-13
updated: 2026-12-03
version: v1.1
---

# PRD: Co-Piloto Financeiro Organizze

## 1. Visão Geral
Este documento detalha os requisitos para o sistema de inteligência financeira pessoal em PostgreSQL que monitora faturas de cartões de crédito (originalmente via API do Organizze + Apple Wallet e, a partir do [Épico E05 — Migração para Meu Pluggy](../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md), via API pessoal do **Meu Pluggy** com varredura 2x/dia e revisão manual mobile-first). O objetivo é fornecer consciência situacional diária e preditiva sobre a saúde financeira.

## 2. Objetivos e Sucesso
*   **Consciência Diária (2x/dia):** Sincronizar faturas dos cartões Santander AA e Itaú Azul via Meu Pluggy às 07:00 e 22:00 BRT *(captura instantânea via Apple Wallet estacionada para épico futuro)*.
*   **Inteligência Preditiva:** Projetar o fechamento do mês baseado na "velocidade" (burn-rate) atual, somando compras confirmadas + parcelas projetadas e abatendo estornos.
*   **Interatividade de Baixo Custo:** Utilizar Telegram (CallMeBot) para entrega dos relatórios diários (07h e 22h BRT) e páginas web leves (`/limites` e revisão mobile-first de transações).
*   **Métrica de Sucesso:** Precisão de fechamento contra os apps dos bancos (bandas em `E05-KR-1`), entrega consistente das varreduras 07h/22h BRT (`E05-KR-2`) e acurácia do de-para inicial de categorias (`E05-KR-3`).

## 3. Experiência do Usuário (User Journeys)

### 3.1. O Gasto Instantâneo (Shadow Hook — Estacionado no E05)
*   **Status:** Temporariamente substituído pela varredura 2x/dia do Meu Pluggy ([E05-OQ-1](../prd-epic-migracao-meu-pluggy/prd-epic-migracao-meu-pluggy.md#open-questions)); previsto para reativação em épico futuro.

### 3.2. O Relatório Diário 2x/dia (The Navigator) e Revisão Mobile-First
*   **Fluxo:** Às 07:00 BRT e às 22:00 BRT, o servidor sincroniza as faturas dos cartões Santander AA e Itaú Azul via Meu Pluggy, calcula o burn-rate sobre as transações confirmadas (incluindo parcelas projetadas do Santander e estornos abatidos) e envia o resumo no Telegram sem alertas de pendências. Ao final do dia, Bruno revisa e confirma/reclassifica (ou ignora) os novos lançamentos em uma página web otimizada para celular.

## 4. Requisitos Funcionais (FRs)

### 4.1. Integração e Captura
*   **FR-01:** *(Estacionado no E05)* O sistema expõe um endpoint Webhook para receber dados de gastos do iOS (isolado da soma Pluggy até futura reintegração).
*   **FR-02:** *(Atualizado pelo E05)* O sistema deve sincronizar 2x/dia (07:00 e 22:00 BRT) com a API pessoal do **Meu Pluggy** (`/bills` e `/v2/transactions`) para os cartões Santander AA e Itaú Azul, removendo a integração descontinuada com a API do Organizze.
*   **FR-03:** *(Estacionado no E05)* Leitura de notificações da Apple Wallet via automação de "Atalhos" do iOS — pausada enquanto a varredura 2x/dia do Pluggy substitui a captura.
*   **FR-04:** *(Estacionado no E05)* **Conciliação Automática (Webhook vs. API):** Pausada para o Apple Wallet; substituída no E05 pela deduplicação por ID Pluggy, reconciliação de parcelas projetadas do Santander e gate de revisão manual mobile-first (`E05-FR-05` a `E05-FR-10`).

### 4.2. Inteligência de Gastos
*   **FR-05:** Calcular o **Burn-Rate Velocity** (Média de gastos diários vs. Dias restantes).
*   **FR-06:** Projetar o saldo final de mês considerando parcelas projetadas (Santander AA) e lançamentos confirmados da fatura atual.
*   **FR-07:** Gerar o **Gráfico Burn-down Textual** para envio via Telegram.

### 4.3. Persistência e Configuração
*   **FR-08:** Armazenar todas as transações em um banco de dados **PostgreSQL**.
*   **FR-09:** O sistema deve ler os limites de categoria diretamente de uma tabela de configuração no PostgreSQL.

## 5. Requisitos Não-Funcionais (NFRs)
*   **NFR-01 (Disponibilidade):** O servidor Python deve estar disponível 24/7 (rodando em Docker/Railway [ASSUNÇÃO]).
*   **NFR-02 (Criptografia em Trânsito):** Toda comunicação (Webhook, APIs) deve obrigatoriamente utilizar HTTPS/TLS 1.2+ para proteger os dados contra interceptação.
*   **NFR-03 (Autenticação do Webhook):** O endpoint de recepção de gastos deve exigir um Token de Autenticação (API Key) no Header, configurado via Atalhos do iOS.
*   **NFR-04 (Conexões Seguras):** O banco de dados PostgreSQL deve utilizar conexões SSL obrigatórias para proteger os dados em trânsito.
*   **NFR-05 (Proteção de Segredos):** Uso estrito de variáveis de ambiente para tokens (Meu Pluggy, Postgres, CallMeBot e API Key web/webhook). Credenciais NUNCA devem aparecer em logs da aplicação.
*   **NFR-06 (Privacidade):** O sistema deve anonimizar ou omitir valores sensíveis em logs de depuração (debug logs).
*   **NFR-07 (Backup e Recuperação):** O banco de dados deve possuir rotina de backup automático para evitar perda de dados históricos.

## 6. Riscos e Dependências
*   **API Meu Pluggy / Open Finance:** Limites de rate-limit, instabilidade dos conectores bancários ou expiração periódica de consentimento Open Finance nos bancos.
*   **iOS Shortcuts:** *(Estacionado no E05)* Mudanças no sistema operacional quando o fluxo Apple Wallet for reativado.
*   **CallMeBot:** Dependência de serviço de terceiro gratuito para o Telegram.

## 7. Próximos Passos (Fases)
*   **Fase 1:** Setup do Postgres e sincronização básica com Organizze.
*   **Fase 2:** Implementação do Webhook e Integração Apple Wallet.
*   **Fase 3:** Lógica de inteligência (Burn-rate) e Notificações Telegram.

## 8. Regras de Negócio e Extração de Dados (Atualizadas pelo E05 — Meu Pluggy)
*   **Filtro Exclusivo de Cartões:** O sistema deve sincronizar SOMENTE lançamentos dos cartões de crédito monitorados (**Santander AA** final `7444` e **Itaú Azul** final `0185`) via Meu Pluggy. Operações de débito, PIX e conta corrente ficam fora do Burn-Rate.
*   **Estratégia Orientada a Faturas e Regras por Banco:** A fatura atual e futuras são alocadas por `invoice_date` (fechamento do ciclo no dia 10). No **Santander AA**, parcelas recorrentes ausentes em `PENDING` são projetadas automaticamente a partir da última fatura fechada (herdando a categoria da parcela anterior e reconciliando sem duplicar no fechamento). No **Itaú Azul**, parcelas futuras em `PENDING` são alocadas por `billForecastDate` sem somar meses futuros no mês atual e sem projeção artificial.
*   **Ciclo do Dia 10 e Cadência 2x/dia:** O ciclo financeiro fecha e inicia no dia 10. Varredura e envio do relatório no Telegram ocorrem às **07:00 BRT e 22:00 BRT**, sem alertas de pendências.
*   **Sinais e Abatimento de Estornos:** Na API do Meu Pluggy, compras chegam positivas (`+`) e estornos/reembolsos reais chegam negativos (`-`). Estornos confirmados **abatem** o gasto da categoria e do total da fatura (podendo deixar o líquido da categoria negativo no mês).
*   **Exclusões Automáticas e Gate de Revisão (Fim do `"ignorar"`):** O marcador manual `"ignorar"` do Organizze foi aposentado. Pagamentos de fatura (`PAGAMENTO DE FATURA` / `PAGAMENTO COM SALDO`) e registros fantasmas do Santander (`billForecastDate` iniciando em `"0001"` com `billPostDate` nulo) são descartados automaticamente na ingestão. Novos lançamentos entram com sugestão inicial do de-para estático no status `pendente` (fora do cálculo do Telegram) até Bruno confirmar, reclassificar entre as 17 categorias ou ignorar na página web mobile-first.
*   **Limites de Categoria:** Mantidas as 17 categorias fixas com fallback interno em centavos e edição pela página `/limites`.
