---
title: "Epic UX Design — Virada de Ciclo, Visão Dupla e Resiliência Pluggy (E07)"
template: ux-epic
version: 1.0.0
status: final
created: "2026-12-11"
updated: "2026-12-11"
sources:
  - _bmad-output/initiative-rel-gastos-organizze/prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-migracao-meu-pluggy/EXPERIENCE.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/DESIGN.md
  - _bmad-output/initiative-rel-gastos-organizze/ux-epic-historico-transacoes/EXPERIENCE.md
  - src/app/services/notify_service.py
  - src/app/services/intel_service.py
  - src/app/api/web_shell.py
  - src/app/api/reviews.py
---

# Epic UX Design — Virada de Ciclo, Visão Dupla e Resiliência Pluggy (E07)

## Table of Contents

- [Context and inherited system](#context-and-inherited-system) — origem no PRD E07, superfícies tocadas e invariantes de UX
- [Surface 1 — Mensagem consolidada do Telegram nos dias 9 e 10](#surface-1--mensagem-consolidada-do-telegram-nos-dias-9-e-10) — anatomia da visão dupla empilhada, preservação dos dias 1–8/11–31 e bloco de saúde Open Finance
- [CallMeBot GET URL budget and deterministic compaction](#callmebot-get-url-budget-and-deterministic-compaction) — física do percent-encoding, medições exatas e cascata Nível 0 → Nível 3
- [Literal Telegram message examples](#literal-telegram-message-examples) — 5 cenários literais verificados (dia 9 normal, dia 10 estourada + alertas, próxima zerada, compactação N1/N2/N3, dia comum + alerta)
- [Surface 2 — Selo de fatura nos cards de `/revisao`](#surface-2--selo-de-fatura-nos-cards-de-revisao) — evolução cirúrgica de `.tx-date` e pill `Próx. fatura` + wireframes ASCII `390px`
- [States and edge cases](#states-and-edge-cases) — matriz completa de estados para Telegram e `/revisao`
- [Accessibility and contrast](#accessibility-and-contrast) — ergonomia mobile Telegram/web, contraste dark mode e zero vazamento
- [Requirements traceability](#requirements-traceability) — cobertura 100% de `E07-FR-05`, `E07-FR-06`, `E07-FR-07`, `E07-FR-09`
- [Out of scope and invariants](#out-of-scope-and-invariants) — fronteiras rígidas do épico

## Context and inherited system

- **Épico de origem:** [Epic PRD — Virada de Ciclo, Visão Dupla e Resiliência Pluggy](../prd-epic-virada-ciclo-e-resiliencia-pluggy/prd-epic-virada-ciclo-e-resiliencia-pluggy.md) (`v1.0.0`), especificando a camada de experiência para **`E07-FR-05`**, **`E07-FR-06`**, **`E07-FR-07`** e **`E07-FR-09`** (complementando os requisitos de motor de sync e higiene de logs `E07-FR-01` a `E07-FR-04`, `E07-FR-08` e `E07-FR-10`).
- **Base visual e comportamental herdada:**
  - Tema Dark Slate e shell web inline em [web_shell.py](../../../src/app/api/web_shell.py), documentados em [ux-epic-migracao-meu-pluggy/DESIGN.md](../ux-epic-migracao-meu-pluggy/DESIGN.md) e [ux-epic-historico-transacoes/DESIGN.md](../ux-epic-historico-transacoes/DESIGN.md).
  - Formatador e cliente CallMeBot GET em [notify_service.py](../../../src/app/services/notify_service.py) e cálculo em centavos assinados em [intel_service.py](../../../src/app/services/intel_service.py).
- **Contratos irmãos deste épico:**
  - [DESIGN.md](./DESIGN.md) — delta mínimo aditivo para `dd/mm · Fat. YYYY-MM`, `.pill-next-invoice` (`Próx. fatura`) em `/revisao` e gramática visual da mensagem empilhada no Telegram.
  - [EXPERIENCE.md](./EXPERIENCE.md) — fluxos passo a passo, matriz de estados, storyboards e tabela completa de microcopy exata em PT-BR.
- **Princípio orientador:** Eliminar o ponto cego da virada nos dias **9 e 10 em BRT** e o ponto cego de falhas Open Finance com **leitura de 10 segundos no celular**, **1 única mensagem no Telegram** dentro do limite GET do CallMeBot, **zero regressão** nos demais dias e **zero ruído visual** em `/revisao`.

---

## Surface 1 — Mensagem consolidada do Telegram nos dias 9 e 10

### Regra de ativação por calendário (BRT `UTC-3`)

| Dias do mês (BRT) | Disparos que usam este formato | Formato da mensagem | Alerta de saúde Open Finance (`E07-FR-09`) |
| --- | --- | --- | --- |
| **Dias `1–8` e `11–31`** | 07h/22h BRT + `POST /api/reports/telegram` | **Formato único atual** (`format_telegram_message` em `notify_service.py`) — 100% preservado | Anexado no rodapé somente se algum cartão estiver degradado |
| **Dias `9` e `10`** | 07h/22h BRT + `POST /api/reports/telegram` | **1 única mensagem empilhada (Visão Dupla)** — Bloco 1 (Fatura Atual) + Bloco 2 (Próxima Fatura) | Anexado no rodapé somente se algum cartão estiver degradado |
| **Qualquer dia no minuto `:30` (`--sync-only`)** | Job horário silencioso | **Nenhuma mensagem enviada** (`E07-INV-4`) | **Nunca enviado no `:30`** (apenas log `pluggy_item_health`) |

### Anatomia da mensagem empilhada (Dias 9 e 10 BRT)

1. **Cabeçalho único (1 linha):** `📊 *Virada de Ciclo — DD/MM*` — ancora imediatamente o usuário no modo especial de dois dias do mês.
2. **Bloco 1 — Fatura Atual (fechando):**
   - **Identificação + prazo real:** `🔒 *Fatura Atual — <Mês>/<AAAA>* (fecha em 1d)` no dia 9 BRT; `(fecha hoje)` no dia 10 BRT.
   - **Progresso + totais (2 linhas):** barra de 10 blocos `[████████░░] XX% · Gasto: R$ X / R$ Y` e `💵 Saldo restante: R$ Z` (com sinal negativo `-R$` se estourada).
   - **Resumo compacto de categorias com atenção (`📌 Atenção:`):** em vez de repetir 17 barras cheias para uma fatura que já está praticamente encerrada (compras até dia 8), lista apenas as categorias **em atenção** ordenadas por criticidade:
     1. Todas as categorias **estouradas** (`remaining_cents < 0`), ordenadas do pior saldo para o menor estouro, exibidas como `- <Categoria>: -R$ X,XX estourou`.
     2. Categorias **pressionadas** (`limit_cents > 0` e `spent_cents / limit_cents >= 0.80` e `remaining_cents >= 0`), ordenadas pelo maior percentual consumido, exibidas como `- <Categoria>: R$ X,XX livre`.
     3. Limitado no Nível 0 a no máximo **6 linhas** (se houver mais categorias estouradas/pressionadas além de 6, acrescenta `(+N outras)`).
     4. Se nenhuma categoria estiver estourada nem `>= 80%`, exibe em 1 linha limpa: `✅ Nenhuma categoria estourada.`
3. **Bloco 2 — Próxima Fatura (em andamento desde o dia 9):**
   - **Identificação:** `🚀 *Próxima Fatura — <Mês>/<AAAA>* (em andamento)` (cobrindo virada de ano `Dez/2026` → `Jan/2027`).
   - **Progresso + comprometido + saldo + ritmo (3 linhas):**
     - `[██░░░░░░░░] XX% · Comprometido: R$ X / R$ Y` (em centavos assinados: soma compras confirmadas desde o dia 9 + parcelas projetadas/futuras confirmadas, abatendo estornos negativos sem `abs()`).
     - `💵 Saldo: R$ Z · ⏳ <N>d · 🎯 R$ W/dia` (dias restantes até o dia 10 do mês seguinte: 32d/31d/29d conforme calendário, e meta diária inteira `remaining // days`).
     - `💳 Parcelados: <N> · ✅ Última parcela: <M>`.
   - **Resumo por categoria (`📋 Por categoria:`):**
     - No Nível 0, exibe **todas as categorias ativas** (`limit_cents > 0` ou `spent_cents != 0`, em ordem alfabética exatamente como hoje) em formato compacto sem barras Unicode (`- <Categoria>: R$ X,XX livre` ou `- <Categoria>: -R$ X,XX estourou`).
     - Caso a próxima fatura ainda esteja **100% zerada** (`total_spent_cents == 0` e todas as categorias com `spent_cents == 0`), condensa para 1 linha informativa: `- Todas as <N> categorias ativas com 100% do limite livre.`
4. **Linha de status geral (1 linha):**
   - Prioridade determinística:
     1. Ambas faturas com `remaining_budget_cents < 0` → `🚨 *ALERTA:* Fatura atual e próxima ultrapassaram o orçamento!`
     2. Apenas fatura atual com `remaining_budget_cents < 0` → `🚨 *ALERTA:* Fatura atual ultrapassou o orçamento!`
     3. Apenas próxima fatura com `remaining_budget_cents < 0` → `🚨 *ALERTA:* Próxima fatura já ultrapassou o orçamento!`
     4. Meta diária da próxima fatura `< 0` → `⚠️ *CUIDADO:* Meta diária da próxima fatura está negativa.`
     5. Caso contrário → `🔥 Mantenha o foco!`
5. **Bloco opcional de Alerta de Saúde Open Finance (`E07-FR-09`) — no rodapé:**
   - **Por que no rodapé (e não no topo)?**
     1. **Ergonomia mobile do Telegram:** quando uma mensagem ultrapassa ~20 linhas, o app do Telegram abre o chat automaticamente **rolado para o final da mensagem** — o rodapé é literalmente a primeira coisa que aparece na tela do Bruno ao abrir a notificação (exatamente onde já ficam `🚨 ALERTA` e `⚠️ CUIDADO`).
     2. **Zero regressão na visão única (dias 1–8 e 11–31):** anexar o alerta no rodapé preserva byte a byte as linhas 1..N do relatório tradicional.
   - **Formato conciso (1–3 linhas no máximo):**
     - Cabeçalho: `⚠️ *Sincronização Open Finance:*`
     - 1 linha por cartão degradado (na ordem fixa `Santander AA`, depois `Itaú Azul`), sem nunca expor `itemId`, códigos crus de API ou credenciais:
       - Erro de login/consentimento (`LOGIN_ERROR`, `WAITING_USER_INPUT`, `USER_INPUT_TIMEOUT`): `- <Cartão>: erro de conexão/consentimento (reconecte no Meu Pluggy).`
       - Atraso `> 24h` (`lastUpdatedAt` antigo sem status de erro): `- <Cartão>: há <H>h sem atualizar (abra o Meu Pluggy).` (com `<H>` inteiro arredondado para baixo, ex.: `36h`).
       - `OUTDATED`, `ERROR`, outro status não saudável ou `lastUpdatedAt` ausente: `- <Cartão>: sincronização indisponível (verifique no Meu Pluggy).`
   - **Prioridade absoluta sob compactação:** o bloco de saúde Open Finance **nunca** é descartado nem truncado em nenhum nível de compactação.

---

## CallMeBot GET URL budget and deterministic compaction

### Física do percent-encoding no CallMeBot (`E07-FR-06`)

Em [notify_service.py](../../../src/app/services/notify_service.py), o envio usa `GET https://api.callmebot.com/text.php?user={encoded_user}&text={encoded_text}` via `urllib.parse.quote`. O custo real na URL difere drasticamente do número de caracteres visíveis:

| Tipo de caractere | Exemplos | Bytes UTF-8 | Tamanho após `urllib.parse.quote` | Impacto prático |
| --- | --- | --- | --- | --- |
| ASCII seguro (`A-Z`, `0-9`, `-`, `_`, `.`, `/`) | `Casa`, `14.591`, `/` | 1 | **1 char** | Muito barato |
| Espaço, quebra de linha, `:`, `,`, `$`, `[`, `]` | ` `, `\n`, `R$`, `[` | 1 | **3 chars** (`%20`, `%0A`, `%24`) | Moderado |
| Acento PT-BR | `á`, `é`, `ó`, `ç`, `ã` | 2 | **6 chars** (`%C3%B3`) | 6x mais caro que ASCII |
| Bloco de barra de progresso | `█`, `░` | 3 | **9 chars** (`%E2%96%88`) | 1 barra `[██░░░]` = **51 chars**! |
| Emoji simples / composto | `📊`, `🔒`, `⚠️` | 4–6 | **12–18 chars** | Usar com parcimônia como âncoras |

- **Por que eliminar barras de 5 blocos nas listas de categoria da visão dupla?** 17 barras `[██░░░]` custam **`~867 chars`** URL-encoded por bloco (`~1.734 chars` se repetidas nos dois blocos). Ao substituí-las por `- Categoria: R$ X,XX livre`, toda a lista de 16–17 categorias da Próxima Fatura cai para **`~950 chars`** URL-encoded, mantendo o **Nível 0 completo em ~2.087–2.256 chars** — praticamente o mesmo tamanho do relatório de fatura única atual (`~2.429 chars`).
- **Teto seguro explícito:** **`MAX_CALLMEBOT_URL_LEN = 3500`** caracteres na URL completa montada (`len(url) <= 3500`, bem abaixo do limite prático de 4.096 bytes de proxies/CallMeBot e do limite de 4.096 caracteres do Telegram).

### Cascata determinística de compactação (Visão Dupla — Dias 9 e 10)

O formatador avalia o comprimento real da URL completa (`len(build_callmebot_url(user, text))`) em ordem estrita e escolhe o primeiro nível que satisfaz **`len(url) <= 3500`**, **sem nunca truncar no meio de uma linha**:

| Nível | Quando dispara | Bloco 1 (Fatura Atual) | Bloco 2 (Próxima Fatura) | Status + Alerta Open Finance | URL típica verificada (`user` 16 chars) |
| --- | --- | --- | --- | --- | --- |
| **Nível 0 (Padrão)** | Sempre tentado primeiro (`compacted=false`) | Totais + barra 10-blocos + até 6 categorias em `📌 Atenção:` (estouradas + `>= 80%`) | Totais + barra 10-blocos + meta diária + parcelados + **todas** as categorias ativas compactas | **100% preservado** | **`2.087–2.256 chars`** (folga `+1.244` a `+1.413`) |
| **Nível 1 (Leve)** | Se Nível 0 `> 3500` (`compacted=true`) | Mantém totais + **apenas categorias estouradas** (`📌 Estouradas (atual):`, sem `>= 80%`; omite sublista se 0 estouradas) | Mantém totais + **todas** as categorias ativas compactas | **100% preservado** | **`~2.079 chars`** (mesmo com alerta) |
| **Nível 2 (Média)** | Se Nível 1 `> 3500` (`compacted=true`) | Mantém totais + até 3 categorias estouradas (`+N estouradas` se houver mais) | Mantém totais + **apenas categorias com gasto ou estouro** (`spent != 0` ou `remaining < 0`) + `(+N categorias sem gasto)` | **100% preservado** | **`~1.762 chars`** |
| **Nível 3 (Executivo)** | Se Nível 2 `> 3500` (`compacted=true`) | Totais + barra + saldo + fechamento (sem lista de categorias) | Totais + barra + saldo + dias + meta diária + parcelados (sem lista de categorias) + nota `📋 Detalhes por categoria omitidos por limite de tamanho.` | **100% preservado** | **`~1.220 chars`** (folga `+2.280`) |

> **Rede de segurança na visão única (dias `1–8` e `11–31`):** O relatório padrão com 16–17 categorias + 2 alertas Open Finance mede **`~2.512–2.687 chars`** URL-encoded (folga de >800 chars abaixo de `3.500`). Se em um cenário extremo (ex.: `CALLMEBOT_USER` muito longo) a visão única com alerta ultrapassar `3.500`, aplica-se fallback progressivo análogo: (1) troca barras `[██░░░]` por `-` nas categorias (economiza ~850 chars preservando todas as categorias), (2) exibe apenas categorias com gasto/estouro, (3) omite lista de categorias com nota explícita — **nunca** removendo totais, meta diária nem o alerta de saúde Open Finance.

---

## Literal Telegram message examples

Todos os exemplos abaixo usam os valores reais de `FALLBACK_LIMITS` (`R$ 17.790,00` total, 16 categorias com limite > 0) e tiveram seus comprimentos URL-encoded verificados via `urllib.parse.quote` com base `https://api.callmebot.com/text.php?user=<16 chars>&text=`.

### Cenário A — Dia 9 normal (Nível 0, sem alerta Open Finance, virada `Dez/2026` → `Jan/2027`)
*Inclui estorno de `-R$ 45,00` em `delivery` na próxima fatura (limite `R$ 750,00` → `R$ 795,00 livre`), validando `E07-INV-2` sem `abs()`. Comprimento real: `1.068` chars brutos / **`2.087` chars URL-encoded**.*

```text
📊 *Virada de Ciclo — 09/12*

🔒 *Fatura Atual — Dez/2026* (fecha em 1d)
[████████░░] 82% · Gasto: R$ 14.591,00 / R$ 17.790,00
💵 Saldo restante: R$ 3.199,00
📌 *Atenção:*
- Casa: -R$ 250,00 estourou
- Compras: -R$ 153,00 estourou
- Outros: -R$ 35,00 estourou
- Diversao-comida: R$ 120,00 livre
- Delivery: R$ 130,00 livre
- Alimentacao casa: R$ 220,00 livre

🚀 *Próxima Fatura — Jan/2027* (em andamento)
[██░░░░░░░░] 25% · Comprometido: R$ 4.610,50 / R$ 17.790,00
💵 Saldo: R$ 13.179,50 · ⏳ 32d · 🎯 R$ 411,85/dia
💳 Parcelados: 14 · ✅ Última parcela: 3
📋 *Por categoria:*
- Alimentacao casa: R$ 1.200,00 livre
- Anuidade: R$ 0,00 livre
- Assinaturas: R$ 260,00 livre
- Beleza: R$ 200,00 livre
- Casa: R$ 1.850,00 livre
- Compras: R$ 640,00 livre
- Delivery: R$ 795,00 livre
- Diversao-comida: R$ 1.300,00 livre
- Diversao-lazer: R$ 1.000,00 livre
- Educacao: R$ 0,00 livre
- Marketing: R$ 799,00 livre
- Outros: R$ 50,00 livre
- Saude: R$ 700,00 livre
- Seguro carro: R$ 0,00 livre
- Transp(ub+gas+vel+ccr): R$ 1.785,50 livre
- Viagem: R$ 2.600,00 livre

🔥 Mantenha o foco!
```

### Cenário B — Dia 10 com fatura atual estourada + Alerta de Saúde Open Finance (2 cartões)
*Demonstra `(fecha hoje)`, alerta de estouro no Bloco 1 e ambos os cartões degradados no rodapé. Comprimento real: `1.161` chars brutos / **`2.256` chars URL-encoded**.*

```text
📊 *Virada de Ciclo — 10/12*

🔒 *Fatura Atual — Dez/2026* (fecha hoje)
[██████████] 100% · Gasto: R$ 18.140,00 / R$ 17.790,00
💵 Saldo restante: -R$ 350,00
📌 *Atenção:*
- Casa: -R$ 420,00 estourou
- Compras: -R$ 180,00 estourou
- Outros: -R$ 35,00 estourou

🚀 *Próxima Fatura — Jan/2027* (em andamento)
[██░░░░░░░░] 27% · Comprometido: R$ 4.860,50 / R$ 17.790,00
💵 Saldo: R$ 12.929,50 · ⏳ 31d · 🎯 R$ 417,08/dia
💳 Parcelados: 14 · ✅ Última parcela: 3
📋 *Por categoria:*
- Alimentacao casa: R$ 1.120,00 livre
- Anuidade: R$ 0,00 livre
- Assinaturas: R$ 260,00 livre
- Beleza: R$ 200,00 livre
- Casa: R$ 1.850,00 livre
- Compras: R$ 520,00 livre
- Delivery: R$ 745,00 livre
- Diversao-comida: R$ 1.300,00 livre
- Diversao-lazer: R$ 1.000,00 livre
- Educacao: R$ 0,00 livre
- Marketing: R$ 799,00 livre
- Outros: R$ 50,00 livre
- Saude: R$ 700,00 livre
- Seguro carro: R$ 0,00 livre
- Transp(ub+gas+vel+ccr): R$ 1.785,50 livre
- Viagem: R$ 2.600,00 livre

🚨 *ALERTA:* Fatura atual ultrapassou o orçamento!

⚠️ *Sincronização Open Finance:*
- Santander AA: há 36h sem atualizar (abra o Meu Pluggy).
- Itaú Azul: erro de conexão/consentimento (reconecte no Meu Pluggy).
```

### Cenário C — Dia 9 com Próxima Fatura ainda zerada (`R$ 0,00`)
*Demonstra transparência quando ainda não há compras confirmadas nem parcelas projetadas confirmadas para o mês seguinte. Comprimento real: `469` chars brutos / **`1.129` chars URL-encoded**.*

```text
📊 *Virada de Ciclo — 09/12*

🔒 *Fatura Atual — Dez/2026* (fecha em 1d)
[███████░░░] 70% · Gasto: R$ 12.488,90 / R$ 17.790,00
💵 Saldo restante: R$ 5.301,10
✅ Nenhuma categoria estourada.

🚀 *Próxima Fatura — Jan/2027* (em andamento)
[░░░░░░░░░░] 0% · Comprometido: R$ 0,00 / R$ 17.790,00
💵 Saldo: R$ 17.790,00 · ⏳ 32d · 🎯 R$ 555,93/dia
💳 Parcelados: 0 · ✅ Última parcela: 0
📋 *Por categoria:*
- Todas as 16 categorias ativas com 100% do limite livre.

🔥 Mantenha o foco!
```

### Cenário D — Degraus determinísticos de compactação (Nível 1 → Nível 2 → Nível 3)

**Nível 1 (compactação leve — omite categorias `>= 80%` no Bloco 1, mantém apenas estouradas + todas do Bloco 2 + alerta):**

```text
📊 *Virada de Ciclo — 09/12*

🔒 *Fatura Atual — Dez/2026* (fecha em 1d)
[████████░░] 82% · Gasto: R$ 14.591,00 / R$ 17.790,00
💵 Saldo restante: R$ 3.199,00
📌 *Estouradas (atual):*
- Casa: -R$ 250,00
- Compras: -R$ 153,00
- Outros: -R$ 35,00

🚀 *Próxima Fatura — Jan/2027* (em andamento)
[██░░░░░░░░] 25% · Comprometido: R$ 4.610,50 / R$ 17.790,00
💵 Saldo: R$ 13.179,50 · ⏳ 32d · 🎯 R$ 411,85/dia
💳 Parcelados: 14 · ✅ Última parcela: 3
📋 *Por categoria:*
[...todas as categorias ativas compactas...]

🔥 Mantenha o foco!

⚠️ *Sincronização Open Finance:*
- Santander AA: há 36h sem atualizar (abra o Meu Pluggy).
```

**Nível 2 (compactação média — Bloco 2 lista apenas categorias com gasto/estouro + contador das zeradas; `~1.762 chars` URL-encoded):**

```text
📊 *Virada de Ciclo — 09/12*

🔒 *Fatura Atual — Dez/2026* (fecha em 1d)
[████████░░] 82% · Gasto: R$ 14.591,00 / R$ 17.790,00
💵 Saldo restante: R$ 3.199,00
📌 *Estouradas (atual):*
- Casa: -R$ 250,00
- Compras: -R$ 153,00
- Outros: -R$ 35,00

🚀 *Próxima Fatura — Jan/2027* (em andamento)
[██░░░░░░░░] 25% · Comprometido: R$ 4.610,50 / R$ 17.790,00
💵 Saldo: R$ 13.179,50 · ⏳ 32d · 🎯 R$ 411,85/dia
💳 Parcelados: 14 · ✅ Última parcela: 3
📋 *Com gasto (próxima):*
- Anuidade: R$ 0,00 livre
- Assinaturas: R$ 260,00 livre
- Casa: R$ 1.850,00 livre
- Compras: R$ 640,00 livre
- Delivery: R$ 795,00 livre
- Educacao: R$ 0,00 livre
- Seguro carro: R$ 0,00 livre
- Transp(ub+gas+vel+ccr): R$ 1.785,50 livre
(+8 categorias sem gasto)

🔥 Mantenha o foco!

⚠️ *Sincronização Open Finance:*
- Santander AA: há 36h sem atualizar (abra o Meu Pluggy).
```

**Nível 3 (resumo executivo — última linha de defesa garantida `< 1.350 chars` URL-encoded, preservando totais, meta diária e alerta Open Finance):**

```text
📊 *Virada de Ciclo — 09/12*

🔒 *Fatura Atual — Dez/2026* (fecha em 1d)
[████████░░] 82% · Gasto: R$ 14.591,00 / R$ 17.790,00
💵 Saldo restante: R$ 3.199,00

🚀 *Próxima Fatura — Jan/2027* (em andamento)
[██░░░░░░░░] 25% · Comprometido: R$ 4.610,50 / R$ 17.790,00
💵 Saldo: R$ 13.179,50 · ⏳ 32d · 🎯 R$ 411,85/dia
💳 Parcelados: 14 · ✅ Última parcela: 3

📋 Detalhes por categoria omitidos por limite de tamanho.

🔥 Mantenha o foco!

⚠️ *Sincronização Open Finance:*
- Santander AA: há 36h sem atualizar (abra o Meu Pluggy).
```

### Cenário E — Dia comum (`1–8` ou `11–31` BRT, ex.: dia 15) com Alerta de Saúde Open Finance
*Formato atual de [notify_service.py](../../../src/app/services/notify_service.py) preservado linha a linha, acrescido apenas do bloco de saúde no rodapé. Comprimento real: `988` chars brutos / **`2.512` chars URL-encoded**.*

```text
📊 *Relatório Burn-down Diário* 📊

Progresso: [████░░░░░░] 42%
💰 Orçamento Total: R$ 17.790,00
💸 Total Gasto: R$ 7.471,80
📉 Gastos Fixos Proj.: R$ 0,00
💵 Saldo Restante: R$ 10.318,20

⏳ Dias Restantes: 26
🎯 Meta Diária: R$ 396,85

💳 Transações Parceladas: 14
✅ Na última parcela: 3

📋 *Por Categoria:*
[██░░░] Alimentacao casa: R$ 680,00 livre
[█████] Anuidade: R$ 0,00 livre
[███░░] Assinaturas: R$ 186,00 livre
[░░░░░] Beleza: R$ 200,00 livre
[██░░░] Casa: R$ 1.420,00 livre
[███░░] Compras: R$ 412,00 livre
[██░░░] Delivery: R$ 440,00 livre
[█░░░░] Diversao-comida: R$ 1.010,00 livre
[░░░░░] Diversao-lazer: R$ 1.000,00 livre
[█████] Educacao: R$ 0,00 livre
[░░░░░] Marketing: R$ 799,00 livre
[██░░░] Outros: R$ 30,00 livre
[█░░░░] Saude: R$ 560,00 livre
[█████] Seguro carro: R$ 0,00 livre
[██░░░] Transp(ub+gas+vel+ccr): R$ 1.120,00 livre
[░░░░░] Viagem: R$ 2.600,00 livre

🔥 Mantenha o foco!

⚠️ *Sincronização Open Finance:*
- Santander AA: há 36h sem atualizar (abra o Meu Pluggy).
```

---

## Surface 2 — Selo de fatura nos cards de `/revisao`

### Mudança cirúrgica em `render_revisao_html()` (`src/app/api/web_shell.py`)

Hoje, em `/revisao` (`web_shell.py` linha 1218), `.tx-date` mostra apenas `09/12`, enquanto em `/transacoes` (`web_shell.py` linha 2128), `.tx-date` já mostra `09/12 · Fat. 2027-01`. No E07:

1. **Alinhamento de `.tx-date`:** passar a renderizar `dd/mm · Fat. YYYY-MM` usando o campo `tx.invoice_date` já retornado por `GET /api/reviews/pending` (sem alteração obrigatória no contrato da API e zero dados no SSR).
   - Extração segura: `extractInvoiceMonth(tx.invoice_date)` lê o prefixo `YYYY-MM` diretamente da string ISO (`String(isoStr).slice(0, 7)` validado por `/^\d{4}-\d{2}$/`), sem deslocamento `-3h` em `invoice_date`, espelhando `_format_invoice_month()` em `src/app/api/transactions.py`.
2. **Detecção do ciclo atual em BRT para destaque visual:**
   - Se `GET /api/reviews/pending` eventualmente incluir `current_cycle_month`, usar o valor do servidor; caso contrário, derivar deterministicamente no cliente usando `BRT = UTC-3` (`day <= 10 ? YYYY-MM : addOneMonth(YYYY-MM)`).
   - Quando `invoiceMonth && invoiceMonth > currentCycleMonth`, renderizar o pill discreto **`Próx. fatura`** (`.pill.pill-next-invoice`, com `title="Entra na próxima fatura (YYYY-MM)"`) reaproveitando os tokens `--projected-bg` / `--projected-text` / `--projected-border`.
3. **Sem poluir o restante do mês:** itens da fatura do ciclo atual (`invoiceMonth <= currentCycleMonth`) exibem apenas `dd/mm · Fat. YYYY-MM` sem pill extra — assim o selo **`Próx. fatura`** funciona como verdadeiro destaque visual nos dias 9 e 10 (ou em compras futuras do Itaú Azul via `billForecastDate`).
4. **Intocáveis:** `/transacoes`, `/limites`, barra de 3 abas, botão `"Gerar relatório no Telegram"`, tela de desbloqueio e rodapé fixo `"Salvar tudo"` permanecem 100% inalterados.

### Wireframe mobile-first — `/revisao` no dia 09/12 (`390px`)

```text
+------------------------------------------+
| [■ Revisão (4) ■] [Transações] [Limites] |  <- 3 colunas iguais (inalterada)
+------------------------------------------+
| Revisão de Gastos                        |
| Ajuste apenas o que precisar e toque em  |
| Salvar tudo no final.                    |
|                                          |
| [      Gerar relatório no Telegram     ] |  <- envia visão dupla nos dias 9-10
|                                          |
| +--------------------------------------+ |  <- Compra dia 9 (Santander) → Próx. fatura
| | [Santander AA] 09/12 · Fat. 2027-01  | |
| | [Próx. fatura] [1/3]       R$ 149,90 | |  <- pill azul-gelo (--projected-*)
| | LOJA ESPORTE ONLINE                  | |
| | [ compras                 ▾][Ignorar]| |
| +--------------------------------------+ |
|                                          |
| +--------------------------------------+ |  <- Estorno dia 9 (Itaú) → Próx. fatura
| | [Itaú Azul] 09/12 · Fat. 2027-01     | |
| | [Próx. fatura] [Estorno]   -R$ 45,00 | |  <- valor verde (--success-text)
| | ESTORNO IFOOD *PEDIDO                | |
| | [ delivery                ▾][Ignorar]| |
| +--------------------------------------+ |
|                                          |
| +--------------------------------------+ |  <- Compra dia 8 noite → Fatura atual
| | [Santander AA] 08/12 · Fat. 2026-12  | |  <- sem pill extra (ciclo atual)
| | [Alterada]                  R$ 86,40 | |  <- borda --warning-text
| | RESTAURANTE DO BAIRRO                | |
| | [ diversao-comida         ▾][Ignorar]| |
| +--------------------------------------+ |
|                                          |
| +--------------------------------------+ |  <- Card marcado Ignorar (opacidade 0.55)
| | [Santander AA] 09/12 · Fat. 2027-01  | |
| | [Próx. fatura]            ~~R$ 12,00~~| |  <- desc e valor tachados
| | ~~ESTACIONAMENTO TESTE~~             | |
| | [ outros (disabled)      ▾][Desfazer]| |
| +--------------------------------------+ |
+------------------------------------------+
| Chave de acesso     [✓] Lembrar neste ap.|
| [ ••••••••••••••••                     ] |
| 3 confirmar · 1 ignorar  Líq.: R$ 191,30 |
| [             Salvar tudo              ] |
+------------------------------------------+
```

---

## States and edge cases

| Superfície | Estado / Caso de borda | Comportamento exato |
| --- | --- | --- |
| **Telegram** | Dia 9 BRT às 07h ou 22h (ou sob demanda) | Visão dupla empilhada: Bloco 1 exibe `(fecha em 1d)` e Bloco 2 exibe `(em andamento)` para o mês seguinte. |
| **Telegram** | Dia 10 BRT às 22h BRT (`01h UTC` do dia 11) | Calendário usa estritamente **BRT (`UTC-3`)**: continua sendo dia 10 → visão dupla com `(fecha hoje)` no Bloco 1. |
| **Telegram** | Dia 11 BRT às 07h BRT | Volta automaticamente ao formato único tradicional mirando o novo ciclo (sem regressão). |
| **Telegram** | Virada de ano (`09/12/2026` e `10/12/2026`) | Bloco 1 = `Dez/2026`, Bloco 2 = `Jan/2027` (`32d` no dia 9 / `31d` no dia 10). |
| **Telegram** | Estorno negativo (`amount_cents < 0`) em qualquer bloco | Soma assinada sem `abs()`; estorno reduz o gasto e pode deixar `remaining_cents > limit_cents` exibido com fidelidade (`R$ 795,00 livre`). |
| **Telegram** | Próxima fatura zerada nos dias 9–10 (`total_spent == 0`) | Bloco 2 é mantido com `[░░░░░░░░░░] 0%`, `R$ 0,00`, meta diária cheia e 1 linha resumo de categorias livres. |
| **Telegram** | URL GET > `3.500` chars no Nível 0 | Desce deterministicamente para Nível 1 → Nível 2 → Nível 3 até `len(url) <= 3500`, sempre por seções inteiras e preservando o alerta Open Finance. |
| **Telegram** | 1 cartão degradado vs. 2 cartões degradados | Bloco `⚠️ *Sincronização Open Finance:*` no rodapé lista 1 ou 2 linhas (ordem fixa: `Santander AA`, `Itaú Azul`), nunca exibindo `itemId` ou segredos. |
| **Telegram** | Degradação detectada no job horário `:30` (`--sync-only`) | **Zero envio** ao Telegram (`E07-INV-4`); alerta aparece apenas no próximo ciclo 07h/22h BRT ou no disparo sob demanda. |
| **`/revisao`** | Compra do dia 8 às 23h50 BRT (dia 9 UTC) | `formatShortDate` em BRT exibe `08/12`; `invoice_date` = `2026-12` → `08/12 · Fat. 2026-12` (sem pill `Próx. fatura`). |
| **`/revisao`** | Compra do dia 9 no Santander AA ou futura no Itaú Azul | `09/12 · Fat. 2027-01` + pill `Próx. fatura` (`.pill-next-invoice`). |
| **`/revisao`** | `tx.invoice_date == null` (defensivo) | Exibe apenas `dd/mm`, sem `· Fat.` e sem pill `Próx. fatura`. |
| **`/revisao`** | Múltiplos pills em tela estreita `360px` | `.tx-pills` faz `flex-wrap: wrap` mantendo `.tx-amount` em `white-space: nowrap` sem overflow horizontal. |
| **`/revisao`** | HTML inicial (SSR) antes do desbloqueio | Zero transações e zero datas/faturas no HTML SSR (`E07-INV-1` / regra `AGENTS.md`). |

---

## Accessibility and contrast

- **Contraste dark mode em `/revisao`:**
  - `.pill-next-invoice`: `#7DD3FC` sobre `#132B3E` = **`~9.1:1`** (WCAG AAA), borda `#1E4A6B` visível sobre `#141E33`.
  - `.tx-date`: `#94A3B8` sobre `#141E33` = **`>= 5.3:1`** (WCAG AA) com `font-variant-numeric: tabular-nums`.
- **Semântica em `/revisao`:**
  - `.pill-next-invoice` inclui `title="Entra na próxima fatura (YYYY-MM)"` para explicar a abreviação sem aumentar a largura do pill em `360px`.
  - Alvos de toque (`>= 44px`), `font-size: 16px` nos `<select>`/`<input>` e ordem de foco não são alterados.
- **Legibilidade no Telegram:**
  - Hierarquia redundante (emoji + texto em negrito + espaçamento) garante leitura acessível em temas claro/escuro e leitores de tela.
  - Mensagem sem corte abrupto de linha e sem jargões técnicos ou dados sensíveis de API.

---

## Requirements traceability

| Requisito PRD | Cobertura UX neste épico | Onde está especificado |
| --- | --- | --- |
| **`E07-FR-05`** | Visão dupla empilhada em 1 única mensagem nos dias 9 e 10 BRT (07h/22h e sob demanda), Bloco 1 fechando (`fecha em 1d` / `fecha hoje` + `Atenção`) + Bloco 2 em andamento (total comprometido, saldo, dias, meta diária, parcelados/última parcela, categorias), preservação 100% do formato único nos dias `1–8` e `11–31`, suporte a próxima fatura zerada e estornos negativos | [Surface 1](#surface-1--mensagem-consolidada-do-telegram-nos-dias-9-e-10), [Literal examples (A, B, C)](#literal-telegram-message-examples), [EXPERIENCE.md](./EXPERIENCE.md#fluxo-1--leitura-da-visão-dupla-empilhada-no-telegram-nos-dias-9-e-10-e07-uj-1--e07-fr-05-e07-fr-06) |
| **`E07-FR-06`** | Orçamento explícito de URL GET do CallMeBot (`<= 3.500` chars após `urllib.parse.quote`), eliminação de barras Unicode nas listas de categoria da visão dupla, medições verificadas e cascata determinística Nível 0 → Nível 1 → Nível 2 → Nível 3 sem corte no meio de linha e com fallback equivalente na visão única | [CallMeBot GET URL budget](#callmebot-get-url-budget-and-deterministic-compaction), [Cenário D](#cenário-d--degraus-determinísticos-de-compactação-nível-1--nível-2--nível-3) |
| **`E07-FR-07`** | Evolução cirúrgica do card pendente em `/revisao` exibindo `dd/mm · Fat. YYYY-MM` (derivado de `invoice_date` sem deslocamento BRT) e pill sutil `.pill-next-invoice` (`Próx. fatura` usando `--projected-*`) quando `invoice_month > current_cycle_month`, zero dados no SSR e zero alteração em `/transacoes` e `/limites` | [Surface 2](#surface-2--selo-de-fatura-nos-cards-de-revisao), [DESIGN.md](./DESIGN.md#components), [EXPERIENCE.md](./EXPERIENCE.md#fluxo-3--revisão-mobile-first-em-revisao-nos-dias-910-com-distinção-de-fatura-e07-uj-1--e07-fr-07) |
| **`E07-FR-09`** | Bloco conciso `⚠️ *Sincronização Open Finance:*` no rodapé da mensagem Telegram (visão única e visão dupla, apenas 07h/22h e sob demanda; nunca `:30`), com microcopy clara por motivo (atraso `> 24h`, erro de conexão/consentimento, indisponibilidade), sem `itemId`/credenciais e com prioridade preservada sob compactação | [Surface 1](#surface-1--mensagem-consolidada-do-telegram-nos-dias-9-e-10), [Cenários B, D e E](#literal-telegram-message-examples), [EXPERIENCE.md](./EXPERIENCE.md#2-telegram--bloco-opcional-de-alerta-de-saúde-open-finance-todos-os-dias-rodapé) |

---

## Out of scope and invariants

- **Duas mensagens separadas no Telegram nos dias 9–10:** descartado; sempre **1 única mensagem empilhada**.
- **Alteração do formato único nos dias `1–8` e `11–31`:** proibido (exceto o bloco opcional de alerta Open Finance no rodapé quando houver degradação real).
- **Disparo de Telegram no job horário `:30` (`--sync-only`):** estritamente proibido (`E07-INV-4`), mesmo com cartão em erro ou >24h sem atualizar.
- **Alterações em `/transacoes` ou `/limites`, ou filtro de fatura em `/revisao`:** fora de escopo; `/revisao` recebe apenas o selo `dd/mm · Fat. YYYY-MM` e o pill `Próx. fatura`.
- **Exposição de `itemId`, `CALLMEBOT_USER`, tokens ou dados no SSR:** estritamente proibido (`E07-INV-1`).
