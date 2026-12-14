---
name: "Co-Piloto Financeiro — Virada de Ciclo, Visão Dupla e Resiliência Pluggy (E07)"
status: final
version: "1.0.0"
sources:
  - ../prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md
  - ../ux-epic-migracao-meu-pluggy/EXPERIENCE.md
  - ../ux-epic-historico-transacoes/EXPERIENCE.md
  - ./DESIGN.md
  - ./ux-epic-virada-ciclo-e-resiliencia-pluggy.md
  - ../../../src/app/services/notify_service.py
  - ../../../src/app/api/web_shell.py
updated: "2026-12-11"
---

# Experience Spine — Virada de Ciclo, Visão Dupla e Resiliência Pluggy (E07)

## Foundation

Extensão operacional das experiências do Co-Piloto Financeiro no **Telegram** (leitura diária às 07h/22h BRT e disparo sob demanda) e na tela mobile-first **`/revisao`** (`360px`–`430px`). O épico resolve o ponto cego real da janela de virada mensal (**dias 9 e 10 em BRT**), quando a fatura do mês corrente está fechando (compras feitas até o dia 8 no Santander AA) ao mesmo tempo em que a próxima fatura já está em andamento (compras desde o dia 9 + parcelas recorrentes projetadas), e fecha o ponto cego de expiração/atraso de conectores Open Finance no Meu Pluggy — sem alterar a experiência consolidada dos dias `1–8` e `11–31`, sem enviar spam no job horário `:30` e sem tocar `/transacoes` ou `/limites`.

## Information Architecture

| Superfície | Quando aparece | Propósito | Cobre FRs |
| --- | --- | --- | --- |
| **Mensagem Empilhada no Telegram (Visão Dupla)** | Exclusivamente nos dias **9 e 10 em BRT** (ciclos 07h/22h BRT e `POST /api/reports/telegram`) | Entregar em **1 única mensagem** o fechamento da fatura atual (Bloco 1) e a largada da próxima fatura (Bloco 2), sempre dentro do teto seguro `<= 3.500` chars URL-encoded | `E07-FR-05`, `E07-FR-06` |
| **Mensagem Única no Telegram (Padrão Existente)** | Dias **1–8** e **11–31 em BRT** (ciclos 07h/22h BRT e `POST /api/reports/telegram`) | Preservar 100% do formato atual sem regressão | `E07-FR-05` |
| **Bloco Opcional de Alerta de Saúde Open Finance (Rodapé do Telegram)** | Em **qualquer dia do mês** (visão única ou dupla), somente às 07h/22h BRT ou sob demanda (nunca no job `:30`), quando `Santander AA` e/ou `Itaú Azul` estiver com erro/expiração ou `> 24h` sem atualizar | Avisar Bruno no mesmo dia qual cartão precisa de reconexão/verificação no Meu Pluggy, com prioridade máxima preservada mesmo sob compactação | `E07-FR-09`, `E07-FR-06` |
| **Selo de Fatura (`Fat. YYYY-MM`) + Pill `Próx. fatura` em `/revisao`** | Em todos os cards pendentes da fila de `/revisao` (pill `Próx. fatura` apenas quando `invoice_month > current_cycle_month` em BRT) | Permitir distinguir em 1 segundo se uma compra pendente entrou na fatura que está fechando ou já caiu na próxima fatura | `E07-FR-07` |

## Key Flows

### Fluxo 1 — Leitura da visão dupla empilhada no Telegram nos dias 9 e 10 (`E07-UJ-1` · `E07-FR-05`, `E07-FR-06`)
*Protagonista:* Bruno, nos dias **9** ou **10** do mês (em BRT), recebendo o relatório agendado das 07h/22h BRT no Telegram ou tocando em **"Gerar relatório no Telegram"** no topo de `/revisao`.

1. Bruno abre a notificação do Telegram no celular (ou recebe a confirmação verde `"Relatório enviado ao Telegram."` em `/revisao` e alterna para o Telegram).
2. Chega **1 única mensagem** com cabeçalho `📊 *Virada de Ciclo — 09/12*` (ou `10/12`) — sem duas mensagens separadas fragmentando a notificação.
3. **Leitura de cima para baixo (10–15 segundos):**
   - **Bloco 1 (`🔒 Fatura Atual — Dez/2026 (fecha em 1d)` / `(fecha hoje)`):** Bruno confere a barra `[████████░░] 83%`, quanto gastou vs. orçamento, o saldo restante e o subbloco **`📌 Atenção:`** destacando apenas as categorias estouradas e mais pressionadas (ou `✅ Nenhuma categoria estourada.`).
   - **Bloco 2 (`🚀 Próxima Fatura — Jan/2027 (em andamento)`):** Bruno já enxerga quanto da próxima fatura nasceu comprometido pelas parcelas recorrentes projetadas + compras desde o dia 9, o saldo livre, dias restantes + meta diária (`⏳ 32d · 🎯 R$ 411,85/dia`), contagem de parcelados e última parcela, e a lista enxuta por categoria (em centavos assinados: estornos negativos aumentam o saldo livre da categoria).
   - **Rodapé de status:** linha única de fechamento (`🚨 *ALERTA:* ...`, `⚠️ *CUIDADO:* ...` ou `🔥 Mantenha o foco!`).
4. **Se a próxima fatura ainda estiver zerada (`R$ 0,00`):** o Bloco 2 continua sendo exibido com barra `[░░░░░░░░░░] 0%`, saldo integral, meta diária inicial e a linha resumida `- Todas as 16 categorias ativas com 100% do limite livre.` — confirmando transparência total sem desperdiçar espaço.
5. **Se a URL GET codificada ameaçar ultrapassar `3.500` chars:** o sistema desce automaticamente pelos degraus determinísticos de compactação (Nível 0 → 1 → 2 → 3), sempre por blocos inteiros (nunca cortando texto no meio de uma linha) e sempre preservando totais, saldos, meta diária, status de alerta e aviso de saúde Open Finance.
6. **Nos dias `1–8` e `11–31` em BRT:** Bruno continua recebendo exatamente o formato tradicional `📊 *Relatório Burn-down Diário* 📊` com 1 única fatura, zero surpresa.

### Fluxo 2 — Leitura e ação sobre o Alerta de Saúde Open Finance no Telegram (`E07-UJ-3` · `E07-FR-09`)
*Protagonista:* Bruno, em qualquer dia do mês (visão única ou visão dupla dos dias 9–10), quando o consentimento Open Finance de `Santander AA` ou `Itaú Azul` expira, retorna erro (`LOGIN_ERROR`, `WAITING_USER_INPUT`, `OUTDATED`, `ERROR`) ou fica `> 24h` sem atualizar.

1. Se a degradação for detectada no job horário silencioso do minuto `:30` (`--sync-only`), o sistema **não envia nada** no Telegram (evitando spam de hora em hora) e apenas registra `pluggy_item_health ... healthy=false` nos logs seguros.
2. No próximo disparo legítimo (07h/22h BRT ou clique em **"Gerar relatório no Telegram"**), o relatório chega normalmente com o bloco **`⚠️ *Sincronização Open Finance:*`** anexado no **rodapé** — exatamente na região inferior onde o Telegram abre uma mensagem longa no celular.
3. Bruno lê em 1 linha qual cartão falhou e o motivo objetivo em português claro:
   - Atraso `> 24h`: `- Santander AA: há 36h sem atualizar (abra o Meu Pluggy).`
   - Erro de login/consentimento (`LOGIN_ERROR` / `WAITING_USER_INPUT` / `USER_INPUT_TIMEOUT`): `- Itaú Azul: erro de conexão/consentimento (reconecte no Meu Pluggy).`
   - Desatualizado ou erro genérico (`OUTDATED` / `ERROR` / `lastUpdatedAt` ausente): `- Santander AA: sincronização indisponível (verifique no Meu Pluggy).`
4. **Clímax:** Bruno abre o app Meu Pluggy no celular, renova o consentimento/sincronização do cartão indicado no mesmo dia e no ciclo seguinte o bloco de alerta desaparece automaticamente — sem jamais expor `itemId`, tokens ou credenciais.

### Fluxo 3 — Revisão mobile-first em `/revisao` nos dias 9–10 com distinção de fatura (`E07-UJ-1` · `E07-FR-07`)
*Protagonista:* Bruno, nos dias 9 e 10 em BRT, abrindo `/revisao` no celular para classificar compras recentes do Santander AA e Itaú Azul antes de salvar em lote.

1. Bruno acessa `/revisao`. O HTML SSR chega vazio de transações; a chave salva em `localStorage` (`copiloto_api_key`) desbloqueia e carrega `GET /api/reviews/pending`.
2. Cada card pendente exibe na faixa superior (`.tx-pills`):
   - Pill do cartão (`Santander AA` / `Itaú Azul`)
   - Data da compra + competência da fatura no mesmo padrão de `/transacoes`: **`08/12 · Fat. 2026-12`** ou **`09/12 · Fat. 2027-01`**
   - Quando a fatura do lançamento for posterior ao ciclo atual em BRT (`2027-01 > 2026-12`), o pill sutil azul-gelo **`Próx. fatura`** aparece logo ao lado da data.
3. Bruno bate o olho na lista e separa instantaneamente:
   - Compra feita em `08/12` às 23h40 BRT → `08/12 · Fat. 2026-12` (sem pill extra → fecha nesta fatura).
   - Compra feita em `09/12` às 10h15 BRT → `09/12 · Fat. 2027-01` + pill **`Próx. fatura`** (já entrou em Jan/2027).
4. Bruno ajusta categorias se necessário (ou marca `Ignorar`), toca em **`Salvar tudo`** no rodapé fixo e, se quiser ver o impacto imediato nos dois blocos, toca em **`Gerar relatório no Telegram`** no topo da tela.
5. **Clímax:** Zero dúvida sobre em qual fatura cada compra pendente será contabilizada após salvar, sem adicionar filtros nem alterar `/transacoes` ou `/limites`.

## State Patterns

| Estado | Superfície | Tratamento visual e comportamental |
| --- | --- | --- |
| **Dia comum (`1–8` ou `11–31` BRT), conectores saudáveis** | Telegram (07h/22h e sob demanda) | Mensagem única atual `📊 *Relatório Burn-down Diário* 📊` 100% preservada, sem bloco de alerta. |
| **Dia comum (`1–8` ou `11–31` BRT), conector degradado** | Telegram (07h/22h e sob demanda) | Mensagem única atual preservada + bloco `⚠️ *Sincronização Open Finance:*` anexado no rodapé. |
| **Dia 9 ou 10 BRT — Nível 0 (padrão)** | Telegram (07h/22h e sob demanda) | 1 mensagem empilhada: Cabeçalho + Bloco 1 (`fecha em 1d` / `fecha hoje` + `Atenção`) + Bloco 2 (`em andamento` + todas as categorias ativas compactas) + Status geral (+ alerta de saúde se degradado). |
| **Dia 9 ou 10 BRT — Próxima fatura zerada** | Telegram (07h/22h e sob demanda) | Bloco 2 mantém barra `[░░░░░░░░░░] 0%`, `R$ 0,00`, meta diária cheia e resumo em 1 linha (`Todas as N categorias ativas com 100% do limite livre.`). |
| **Dia 9 ou 10 BRT — Compactação Nível 1 / 2 / 3** | Telegram (quando `len(url) > 3500`) | Redução determinística por seção inteira (N1: só estouradas no Bloco 1 → N2: só categorias com gasto/estouro no Bloco 2 → N3: resumo executivo sem listas de categorias), preservando sempre totais, saldos, meta diária e alerta Open Finance. |
| **Job horário `:30` (`--sync-only`), qualquer estado** | Background CRON | Silêncio absoluto no Telegram (`E07-INV-4`); registra apenas logs seguros (`pluggy_item_health`, `hourly_sync_run`). |
| **Card pendente do ciclo atual em `/revisao`** | `/revisao` | `.tx-date` exibe `dd/mm · Fat. YYYY-MM`; **não** exibe pill `Próx. fatura`. |
| **Card pendente de fatura futura em `/revisao`** | `/revisao` | `.tx-date` exibe `dd/mm · Fat. YYYY-MM` + `.pill-next-invoice` (`Próx. fatura`) em azul-gelo. |
| **Card pendente sem `invoice_date` (fallback defensivo)** | `/revisao` | `.tx-date` exibe apenas `dd/mm` sem `· Fat.` e sem pill `Próx. fatura`. |
| **Card de fatura futura marcado como `Ignorar` em `/revisao`** | `/revisao` | Card recebe `.ignored` (`opacity: 0.55`), valor/descrição tachados; `Fat. YYYY-MM` e `Próx. fatura` permanecem visíveis atenuados sem tachado. |

### Storyboards de keyframes

- **Telegram — Virada dia 9/10 com alerta:**
  `K0 (07:00 BRT dia 10 — cron executa sync + GET /items)` → `K1 (Detecta dia 10 BRT + Santander AA há 36h sem atualizar)` → `K2 (Monta 1 mensagem empilhada Bloco 1 fecha hoje + Bloco 2 Jan/2027 + rodapé ⚠️ Sincronização Open Finance)` → `K3 (Valida len(url) <= 3500 → envia via CallMeBot com httpx em WARNING)` → `K4 (Bruno abre Telegram já posicionado no rodapé: vê alerta Open Finance + status da virada e sobe 1 swipe para conferir Bloco 1 e Bloco 2)`.
- **Web `/revisao` — Revisão no dia 9:**
  `K0 (Bruno abre /revisao às 19:35 BRT após sync :30)` → `K1 (Fila carrega 3 itens: 1 de 08/12 em Fat. 2026-12 e 2 de 09/12 em Fat. 2027-01 com pill Próx. fatura)` → `K2 (Bruno confirma categorias e toca em Salvar tudo)` → `K3 (Toca em Gerar relatório no Telegram → recebe imediatamente a visão dupla atualizada no celular)`.

## Voice and Tone

Mantém o português brasileiro direto, calmo e acionável de E05/E06 — zero jargão técnico (`LOGIN_ERROR`, `billId`, `414 URI Too Long`, `itemId`, `sync-only`) nas superfícies voltadas ao Bruno.

### Microcopy Table (PT-BR exata)

#### 1. Telegram — Visão Dupla Empilhada (Dias 9 e 10 em BRT)

| Contexto / Elemento | Microcopy exata |
| --- | --- |
| **Cabeçalho da mensagem (dia 9 ou 10)** | `📊 *Virada de Ciclo — DD/MM*` |
| **Título Bloco 1 — dia 9 BRT** | `🔒 *Fatura Atual — <Mês>/<AAAA>* (fecha em 1d)` |
| **Título Bloco 1 — dia 10 BRT** | `🔒 *Fatura Atual — <Mês>/<AAAA>* (fecha hoje)` |
| **Linha de progresso Bloco 1** | `[████████░░] XX% · Gasto: R$ X.XXX,XX / R$ Y.YYY,YY` |
| **Linha de saldo Bloco 1** | `💵 Saldo restante: R$ X.XXX,XX` *(ou `-R$ X.XXX,XX`)* |
| **Subbloco categorias Bloco 1 — Nível 0 (há atenção/estouro)** | `📌 *Atenção:*` seguido de `- <Categoria>: -R$ X,XX estourou` ou `- <Categoria>: R$ X,XX livre` *(e `(+N outras)` se houver mais de 6)* |
| **Subbloco categorias Bloco 1 — Nível 1 (compactação leve)** | `📌 *Estouradas (atual):*` seguido de `- <Categoria>: -R$ X,XX` *(ou omitido se 0 estouradas)* |
| **Subbloco categorias Bloco 1 — tudo folgado (0 estouradas e 0 >= 80%)** | `✅ Nenhuma categoria estourada.` |
| **Título Bloco 2** | `🚀 *Próxima Fatura — <Mês>/<AAAA>* (em andamento)` |
| **Linha de progresso Bloco 2** | `[██░░░░░░░░] XX% · Comprometido: R$ X.XXX,XX / R$ Y.YYY,YY` |
| **Linha de saldo/meta Bloco 2** | `💵 Saldo: R$ X.XXX,XX · ⏳ <N>d · 🎯 R$ X,XX/dia` |
| **Linha de parcelados Bloco 2** | `💳 Parcelados: <N> · ✅ Última parcela: <M>` |
| **Subbloco categorias Bloco 2 — Nível 0 / Nível 1** | `📋 *Por categoria:*` seguido de `- <Categoria>: R$ X,XX livre` *(ou `-R$ X,XX estourou`)* |
| **Subbloco categorias Bloco 2 — Próxima fatura zerada (`total_spent == 0` e todas com gasto 0)** | `📋 *Por categoria:*` seguido de `- Todas as <N> categorias ativas com 100% do limite livre.` |
| **Subbloco categorias Bloco 2 — Nível 2 (compactação média)** | `📋 *Com gasto (próxima):*` seguido apenas das categorias com `spent != 0` ou `remaining < 0` + `(+N categorias sem gasto)` |
| **Nota de compactação — Nível 3 (resumo executivo)** | `📋 Detalhes por categoria omitidos por limite de tamanho.` |
| **Rodapé de status — ambas faturas estouradas** | `🚨 *ALERTA:* Fatura atual e próxima ultrapassaram o orçamento!` |
| **Rodapé de status — apenas fatura atual estourada** | `🚨 *ALERTA:* Fatura atual ultrapassou o orçamento!` |
| **Rodapé de status — apenas próxima fatura estourada** | `🚨 *ALERTA:* Próxima fatura já ultrapassou o orçamento!` |
| **Rodapé de status — meta diária da próxima negativa (sem estouro no total)** | `⚠️ *CUIDADO:* Meta diária da próxima fatura está negativa.` |
| **Rodapé de status — dentro do orçamento** | `🔥 Mantenha o foco!` |

#### 2. Telegram — Bloco Opcional de Alerta de Saúde Open Finance (Todos os dias, rodapé)

| Condição detectada em `GET /items/{itemId}` | Microcopy exata |
| --- | --- |
| **Cabeçalho do bloco (1 ou 2 cartões degradados)** | `⚠️ *Sincronização Open Finance:*` |
| **Erro de login, consentimento expirado ou ação pendente (`LOGIN_ERROR`, `WAITING_USER_INPUT`, `USER_INPUT_TIMEOUT`)** | `- <Cartão>: erro de conexão/consentimento (reconecte no Meu Pluggy).` |
| **Atraso > 24h com status não-erro (`lastUpdatedAt` antigo)** | `- <Cartão>: há <H>h sem atualizar (abra o Meu Pluggy).` *(ex.: `há 36h sem atualizar`)* |
| **Status `OUTDATED`, `ERROR`, outro status diferente de `UPDATED`/`UPDATING`, ou `lastUpdatedAt` ausente** | `- <Cartão>: sincronização indisponível (verifique no Meu Pluggy).` |
| **Nomes de cartão permitidos (`<Cartão>`)** | `Santander AA` \| `Itaú Azul` *(nunca `santander_aa`, `itau_azul` ou `itemId`)* |

#### 3. Web `/revisao` — Selo de Fatura e Pill de Próxima Fatura

| Contexto / Elemento | Microcopy exata |
| --- | --- |
| **Data + competência da fatura (`.tx-date`)** | `DD/MM · Fat. YYYY-MM` *(ex.: `09/12 · Fat. 2027-01`)* |
| **Data sem `invoice_date` (fallback defensivo)** | `DD/MM` |
| **Pill de fatura posterior ao ciclo atual BRT (`.pill-next-invoice`)** | `Próx. fatura` |
| **Tooltip / `title` acessível do pill `Próx. fatura`** | `Entra na próxima fatura (YYYY-MM)` |
| **Abreviaturas de mês PT-BR (Telegram)** | `Jan`, `Fev`, `Mar`, `Abr`, `Mai`, `Jun`, `Jul`, `Ago`, `Set`, `Out`, `Nov`, `Dez` |

| Fazer | Evitar |
| --- | --- |
| `Santander AA: há 36h sem atualizar (abra o Meu Pluggy).` | `santander_aa status=OUTDATED stale_hours=36.4 itemId=abc...` |
| `🔒 *Fatura Atual — Dez/2026* (fecha em 1d)` | `Ciclo N (2026-12) — days_remaining=1` |
| `09/12 · Fat. 2027-01` + `[Próx. fatura]` | `09/12 (invoice_date=2027-01-10T00:00:00Z)` |
| `📋 Detalhes por categoria omitidos por limite de tamanho.` | Truncamento bruto `...R$ 1.20` cortado no meio da linha |

## Accessibility Floor

- **Tela `/revisao`:**
  - `.pill-next-invoice` atinge contraste **`~9.1:1`** (`#7DD3FC` sobre `#132B3E`, WCAG AAA) e carrega atributo `title="Entra na próxima fatura (YYYY-MM)"` para contexto adicional sem poluir visualmente o card.
  - `.tx-date` preserva contraste **`>= 5.3:1`** (`#94A3B8` sobre `#141E33`) e `tabular-nums` para alinhamento vertical consistente de datas e competências `YYYY-MM`.
  - Nenhum controle interativo novo é adicionado em `/revisao` — alvos de toque `>= 44px` (`<select>`, `Ignorar`, `Salvar tudo`, `Gerar relatório no Telegram`) e `font-size: 16px` permanecem intactos.
  - Zero dados financeiros no HTML SSR de `/revisao`.
- **Telegram:**
  - Toda informação crítica é comunicada por texto explícito (não apenas por emoji ou cor), funcionando tanto em modo claro quanto escuro do Telegram iOS/Android/Desktop e com leitores de tela (VoiceOver/TalkBack).
  - Zero vazamento de credenciais (`CALLMEBOT_USER`, `itemId`, chaves Pluggy) na mensagem ou em logs HTTP.
