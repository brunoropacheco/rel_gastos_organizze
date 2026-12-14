---
type: epic
title: "Virada de Ciclo, Visão Dupla e Resiliência Pluggy"
parent: initiative-rel-gastos-organizze
covers: [R19]
sources:
  - _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md
companions:
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/arch-epic-virada-ciclo-e-resiliencia-pluggy/arch-epic-virada-ciclo-e-resiliencia-pluggy.md
after: [epic-historico-transacoes]
status: done
refined: true
risk: medium
---

# Virada de Ciclo, Visão Dupla e Resiliência Pluggy

## Description

Blinda a virada mensal do ciclo financeiro e a operação contínua do Meu Pluggy sobre a base consolidada de E05/E06 sem nenhuma migração Alembic (`AD-5`), resolvendo os quatro problemas reais observados na virada de 11/12/2026: (1) aloca transações `PENDING` do Santander AA pelo corte real do dia 8 em BRT (`UTC-3`), reconcilia a fatura recém-fechada (`prev_cycle_month`) nos dias 11–13 pela verdade oficial de `/bills` com regra anti-backfill (`E07-OQ-2`), projeta parcelas recorrentes antecipadamente nos dias 9–10 e em atrasos de `/bills` com deduplicação forte em 3 camadas e corrige a herança em `_find_previous_confirmed_installment`; (2) entrega **1 única mensagem empilhada de visão dupla no Telegram** nos dias 9 e 10 em BRT (ciclos 07h/22h e `POST /api/reports/telegram`) com teto explícito de URL CallMeBot (`<= 3.500` chars) e selo `dd/mm · Fat. YYYY-MM` + pill `Próx. fatura` em `/revisao`, preservando 100% do formato único nos demais dias; (3) adiciona monitoramento proativo da saúde dos itens Pluggy (`GET /items/{itemId}`) com alerta conciso no rodapé do Telegram (nunca no job horário `:30` `--sync-only`); e (4) rebaixa os loggers `httpx`/`httpcore` para `WARNING` e remove query strings em erros CallMeBot para eliminar qualquer vazamento de credenciais ou texto do relatório financeiro nos logs.

## Outcome

Bruno atravessa a virada mensal (dias 8 a 15) sem pontos cegos, parcelas duplicadas ou compras em fatura errada pós-`/bills` (`E07-KR-1`: diferença ≤ R$ 1,00 / R$ 0,00 vs. bancos), recebe 4/4 ciclos agendados + sob demanda nos dias 9 e 10 em 1 única mensagem empilhada dentro do teto seguro do CallMeBot sem regressão nos demais dias (`E07-KR-2`), é avisado proativamente no Telegram no mesmo dia em caso de erro ou atraso `> 24h` nos conectores Open Finance com silêncio absoluto no job `:30` (`E07-KR-3`) e opera com zero vazamento de `CALLMEBOT_USER`, `itemId`, credenciais Pluggy ou texto do relatório nos logs HTTP (`E07-KR-4`).

## Requirements

- R1 (E07-FR-01): Alocar `invoice_date` preliminar de transações `PENDING` (`billId == null`) do cartão Santander AA em `sync_service.py` com base na data da compra convertida para BRT (`UTC-3` — `day <= 8` no mês da compra, `day >= 9` no mês seguinte, respeitando piso `>= card_open_month` e fallback `card_open_month` se `date` ausente/inválido), mantendo a alocação do Itaú Azul via `billForecastDate` integralmente intocada.
- R2 (E07-FR-02): Garantir prevalência da competência oficial de `/bills` (`billId != null`) corrigindo automaticamente `invoice_date` sem jamais violar `E07-INV-3` (`category_name`, `suggested_category`, `review_status` e `reviewed_at` intactos), estendendo a janela de processamento para aceitar `prev_cycle_month` (reconciliação de existentes e promoção in-place de projeções nos dias 11–13) com regra anti-backfill (`E07-OQ-2`: transações inéditas de `prev_cycle_month` e faturas `< prev_cycle_month` descartadas como `skipped_historical`).
- R3 (E07-FR-03): Projetar antecipadamente parcelas recorrentes `N+1/T` (`1 <= N < T`, `amount_cents > 0`, `review_status != "ignorada"`) do Santander AA a partir das parcelas ativas no PostgreSQL nos dias 9–10 em BRT (`next_cycle_month`) e sempre que `card_open_month < current_cycle_month` (atraso de `/bills`), protegendo toda projeção (pós-`/bills` e antecipada) com deduplicação forte em 3 camadas (`projection_key`, parcela real 1-para-1 e projeção existente 1-para-1 no mês-alvo).
- R4 (E07-FR-04): Corrigir `_find_previous_confirmed_installment` para buscar primeiro por `external_id` (retornando `None` imediato se encontrada não confirmada) e, no fallback por `(card_key, prev_installment, total_installments, review_status="confirmada", merchant_key, amount_compatible)`, remover a restrição `external_id IS NULL` priorizando `prev_invoice_month`, garantindo herança de categoria e confirmação mesmo quando a Pluggy troca o `external_id` de `PENDING` para `POSTED`.
- R5 (E07-M1): Emitir telemetria segura de virada e reconciliação por competência (`pluggy_sync_summary` acrescido de `projected_early` e `invoice_date_corrected` + `cycle_reconciliation` por ciclo calculado), sem valores individuais nem credenciais, sustentando auditoria de `E07-KR-1`.
- R6 (E07-FR-05): Generalizar retrocompatibilmente `intel_service.py` com `target_cycle_month` opcional e enviar **1 única mensagem resumida empilhada** no Telegram exclusivamente nos dias **9 e 10 em BRT** (ciclos 07h/22h BRT e `POST /api/reports/telegram`) contendo Bloco 1 (Fatura Atual fechando: `fecha em 1d`/`fecha hoje` + categorias em `Atenção`) e Bloco 2 (Próxima Fatura em andamento: comprometido, saldo, dias, meta diária, parcelados/última parcela e categorias em centavos assinados sem `abs()`, inclusive quando zerada), preservando byte-a-byte o relatório de fatura única nos dias `1–8` e `11–31`.
- R7 (E07-FR-06): Garantir que toda mensagem enviada ao CallMeBot (visão dupla e visão única com eventual alerta de saúde) permaneça em `len(build_callmebot_url(user, text)) <= 3500` após `urllib.parse.quote`, utilizando listas compactas sem barras Unicode na visão dupla e cascata determinística Nível 0 → Nível 1 → Nível 2 → Nível 3 por seções inteiras (com rede de segurança análoga na visão única), sem truncar linhas e preservando totais, meta diária e alertas Open Finance.
- R8 (E07-FR-07): Adicionar os campos aditivos `current_cycle_month` e `invoice_month` em `GET /api/reviews/pending` (`schemas/review.py`, `api/reviews.py`) e exibir nos cards pendentes de `/revisao` (`web_shell.py`) o selo `dd/mm · Fat. YYYY-MM` e o pill discreto `Próx. fatura` (`.pill-next-invoice` usando `--projected-*`, somente quando `invoice_month > current_cycle_month`), sem dados financeiros no SSR e sem alterar `/transacoes` ou `/limites`.
- R9 (E07-M2): Registrar telemetria estruturada segura `telegram_report_dispatch` (`mode`, `cycles`, `compaction_level`, `compacted`, `encoded_len`, `alerts_count`, `status`) em 07h/22h BRT e sob demanda, sem texto do relatório nem `CALLMEBOT_USER`, comprovando `E07-KR-2`.
- R10 (E07-FR-08): Monitorar proativamente a saúde dos itens Pluggy via `GET /items/{itemId}` (`PluggyClient.fetch_item`, `PluggyItemHealth`, `evaluate_item_health` e helper read-only `fetch_cards_health` com timeout 5s/0 retries) para `Santander AA` e `Itaú Azul`, classificando erros de login/consentimento (`auth_error`), indisponibilidade/ausência de `lastUpdatedAt` (`unavailable`) e atraso `> 24h` (`stale`), com degradação graciosa que nunca derruba o sync nem o envio do relatório.
- R11 (E07-FR-09): Anexar no rodapé do relatório Telegram o bloco conciso `⚠️ *Sincronização Open Finance:*` (prioridade máxima sob compactação, ordem fixa `Santander AA` → `Itaú Azul`, microcopy PT-BR sem `itemId`/credenciais) exclusivamente nos ciclos 07h/22h BRT (reaproveitando `summary.item_health`) e em `POST /api/reports/telegram` (via `fetch_cards_health()`), preservando silêncio absoluto no job horário `:30` (`--sync-only`, `E07-INV-4`).
- R12 (E07-FR-10): Criar `src/app/core/logging.py` (`configure_third_party_loggers()`) rebaixando `httpx` e `httpcore` para `WARNING` na inicialização de `src/app/main.py` (módulo + `lifespan`) e `src/scripts/run_cron.py`, endurecer `send_telegram_message()` para jamais logar query strings (`user=`/`text=`) em erros HTTP e incluir `pluggy_item_id_santander`/`pluggy_item_id_itau` na redação defensiva.
- R13 (E07-M3): Emitir telemetria estruturada segura `pluggy_item_health` (`card`, `status`, `execution_status`, `stale_hours`, `alert`) por cartão em todas as varreduras (`:30` e `07h/22h BRT`) e em `fetch_cards_health()`, sem `itemId` nem credenciais, comprovando `E07-KR-3`.
- R14 (E07-M4): Garantir por auditoria e testes automatizados anti-vazamento que `httpx`/`httpcore` permaneçam em `WARNING` e que nenhuma credencial (`CALLMEBOT_USER`, `itemId`, chaves Pluggy) nem texto/valores do relatório apareçam em logs de sucesso ou erro, comprovando `E07-KR-4`.

## Constraints

- `E07-INV-1` (Sigilo absoluto de credenciais e privacidade financeira em logs): Nenhuma credencial (`CALLMEBOT_USER`, `PLUGGY_*`, `WEBHOOK_API_KEY`, `DATABASE_URL`), `itemId` nem texto/valores do relatório podem aparecer em logs ou respostas HTTP; `httpx`/`httpcore` em `WARNING`; `/revisao` SSR sem dados financeiros (`AD-6`, `AD-7`).
- `E07-INV-2` (Aritmética em centavos inteiros assinados): Todo valor monetário permanece inteiro assinado (`amount_cents`), sem floats e sem `abs()`, com estornos negativos (`< 0`) abatendo categoria e total em ambas as faturas da visão dupla (`AD-4`).
- `E07-INV-3` (Imutabilidade pós-revisão): Re-syncs, projeções antecipadas, promoção in-place e reconciliação de `billId` oficial em `prev_cycle_month` ou `current_cycle_month` nunca sobrescrevem `category_name`, `suggested_category`, `review_status` ou `reviewed_at` de transações `confirmada` ou `ignorada` (`AD-2`, `AD-3`).
- `E07-INV-4` (Silêncio estrito do job horário `:30` / `--sync-only`): `run_hourly_sync()` continua estritamente proibido de calcular burn-rate ou disparar Telegram mesmo quando detectar cartão degradado em `GET /items/{itemId}` (`AD-5`).
- `E07-INV-5` (Isolamento de escopo e zero regressão): Apenas `santander_aa` e `itau_azul` via Meu Pluggy entram no pipeline; `source="webhook"` permanece isolado; 17 categorias fixas de `FALLBACK_LIMITS`; Itaú Azul mantém alocação via `billForecastDate` sem projeção artificial; e dias `1–8` e `11–31` em BRT mantêm formato único no Telegram (`AD-1`, `AD-4`, `AD-7`).
- Contratos arquiteturais vinculantes `AD-1` a `AD-7`: Corte real dia 8 BRT Santander + Itaú intocado (`AD-1`), janela `prev_cycle_month` com prevalência `billId` e anti-backfill `E07-OQ-2` (`AD-2`), projeção antecipada + deduplicação em 3 camadas + herança sem `external_id IS NULL` (`AD-3`), visão dupla unificada + cascata N0→N3 `<= 3.500` chars + selo/pill em `/revisao` (`AD-4`), saúde Pluggy read-only sem migração Alembic `E07-OQ-1` + silêncio `:30` (`AD-5`), higiene HTTP `httpx`/`httpcore` em `WARNING` + hardening CallMeBot (`AD-6`), e retrocompatibilidade total de assinaturas públicas e suíte existente (`AD-7`).

## Done when

- **Precisão contábil na janela de virada — dias 8–13 (`E07-KR-1`):** `pluggy_sync_summary` e `cycle_reconciliation` (`E07-M1`) comprovam 0 parcelas duplicadas, 0 compras em fatura errada pós-`/bills` e diferença ≤ R$ 1,00 (meta excelente R$ 0,00) frente aos apps Santander AA e Itaú Azul.
- **Entrega confiável da visão dupla nos dias 9 e 10 (`E07-KR-2`):** Logs `telegram_report_dispatch` (`E07-M2`) comprovam 4/4 ciclos agendados (07h/22h BRT) + disparo sob demanda entregues em 1 única mensagem empilhada com `encoded_len <= 3500`, 0 erros HTTP 414, 0 truncamentos e 0 regressões nos dias `1–8` e `11–31`.
- **Detecção proativa da saúde Open Finance (`E07-KR-3`):** Logs `pluggy_item_health` (`E07-M3`) cobrem 100% das varreduras sem `itemId`/credenciais, sinalizam no Telegram 100% das falhas ou atrasos `> 24h` nos ciclos 07h/22h e sob demanda, com 0 falsos positivos e 0 envios indevidos no job `:30`.
- **Zero vazamento em logs HTTP (`E07-KR-4`):** Auditoria dos logs do serviço web e do CRON (`E07-M4`) comprova 0 ocorrências de `CALLMEBOT_USER`, `itemId`, credenciais Pluggy e 0 linhas `INFO` de `httpx`/`httpcore` expondo texto ou valores do relatório.
- Suíte `pytest tests/` integralmente verde cobrindo `E07-S1`, `E07-S2` e `E07-S3` em SQLite em memória, sem regressões nos contratos de E05/E06 (`/revisao`, `/transacoes`, `/limites`, `/api/reports/telegram`, `/api/webhooks/transactions`, `sync_service`, `intel_service`, `notify_service`, `run_cron`).

## Boundaries

- **Zero migração Alembic (`AD-5`):** Nenhuma alteração de schema DDL; reutilizar integralmente a revisão `9b7d2e4c1a80`.
- **Itaú Azul intocado (`AD-1`, `E07-INV-5`):** Não alterar a alocação via `billForecastDate` nem introduzir projeção artificial para o Itaú Azul.
- **Fora de escopo neste épico:** Duas mensagens separadas no Telegram nos dias 9–10; alterações no formato dos dias `1–8` e `11–31` (além do bloco opcional de saúde no rodapé); alterações em `/transacoes`, `/limites` ou `POST /api/reviews/batch`; disparo Telegram no job horário `:30` (`--sync-only`); carga retroativa de faturas anteriores a `prev_cycle_month`; reativação do webhook Apple Wallet / iOS Shortcuts (`E05-OQ-1`, mantido estacionado); conta corrente, débito, PIX e multiusuário.
- **Must not change:** Compatibilidade retroativa das assinaturas públicas (`AD-7`), `_report_lock` (`HTTP 409`) em `src/app/api/reports.py`, proteção `X-API-Key` (`verify_webhook_api_key`), `env >> /etc/environment` em `entrypoint.sh`, conjunto das 17 chaves exatas de `FALLBACK_LIMITS` e isolamento de `source="webhook"`.

## References

- parent — _bmad-output/initiative-rel-gastos-organizze/initiative-rel-gastos-organizze.md, section Requirements (R19)
- prd — _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/ux-epic-virada-ciclo-e-resiliencia-pluggy.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/DESIGN.md
- design — _bmad-output/initiative-rel-gastos-organizze/ux-epic-virada-ciclo-e-resiliencia-pluggy/EXPERIENCE.md
- architecture — _bmad-output/initiative-rel-gastos-organizze/arch-epic-virada-ciclo-e-resiliencia-pluggy/arch-epic-virada-ciclo-e-resiliencia-pluggy.md

## Notes

- Waits on epic-historico-transacoes because: estende a base operacional consolidada de E05/E06 (shell web 3 abas em `web_shell.py`, `sync_service.py`, `intel_service.py`, `notify_service.py`, `report_service.py` e `run_cron.py`) sobre o schema `9b7d2e4c1a80` já concluído.
- Decision: 2026-12-11 — Fatiamento adotado verbatim do `Chunky story slice map` de `prd-epic-virada-ciclo-e-resiliencia-pluggy.md` em 3 stories verticais sequenciais (`7.1 → 7.2 → 7.3`), todas detalhadas e prontas para execução (`refined: true`), com risco `medium` no épico e nas três stories.
- Decision: 2026-12-11 — Questões abertas técnicas encerradas na arquitetura (`arch-epic-virada-ciclo-e-resiliencia-pluggy.md`): `E07-OQ-1` fechada em `AD-5` (`fetch_cards_health` read-only com timeout 5s/0 retries sob demanda, zero migração Alembic) e `E07-OQ-2` fechada em `AD-2` (regra anti-backfill para transações inéditas de `prev_cycle_month`).
- Decision: 2026-12-11 — Este épico encerra formalmente `E05-OQ-2` (alerta proativo Open Finance) e `E06-OQ-1` (visão dupla nos dias 9 e 10); permanece estacionado apenas `E05-OQ-1` (Apple Wallet / iOS Shortcuts).
