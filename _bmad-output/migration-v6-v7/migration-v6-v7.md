---
type: migration
title: "Migration v6 to v7 — rel_gastos_organizze"
status: done
created: 2026-12-01
---

# Migration v6 → v7 (`method`): `rel_gastos_organizze`

## Backup

- Path: `.v6-v7-migration-backup-20261201-2126/` (ignored via `.gitignore` holding `*`; never staged or committed).
- Contains full copy of `_bmad/` (from v6 cleanup) and `_bmad-output/` (26 files verified before moves).

## Questions & Answers

| Question | Answer | Reason |
|---|---|---|
| Planning content in `_bmad-output/planning-artifacts` and implementation content in `_bmad-output/implementation-artifacts` — anything elsewhere? | Yes; none elsewhere (`brainstorming/` belongs to the same initiative) | Confirmed by user ("pode migrar tudo") |
| Keep planning files in this repository or split to separate repo / workspace? (`workspace`) | Keep in this repository (`monorepo`) | Confirmed by user |
| Fold unstarted stories' build records into entries? | N/A — all 11 epic stories and 1 standalone spec are `done` | Every story keeps its full build record as `story-<slug>-plan.md` |

## Move Map

### Documents (`_bmad-output/initiative-rel-gastos-organizze/`)

- `_bmad-output/planning-artifacts/` → `_bmad-output/initiative-rel-gastos-organizze/`
- `prd/v1/` → `prd-v1/` (main file `prd.md` → `prd-v1.md`, with `addendum.md` and `.decision-log.md`)
- `product-brief/` → `product-brief/` (main file `brief.md` → `product-brief.md`, with `addendum.md`)
- `architecture.md` → `architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md`
- `implementation-readiness-report-2026-06-23.md` → `implementation-readiness-report-2026-06-23/implementation-readiness-report-2026-06-23.md`
- `_bmad-output/brainstorming/brainstorming-session-2026-06-07-10-00-00.md` → `brainstorming-session-2026-06-07-10-00-00/brainstorming-session-2026-06-07-10-00-00.md`
- `_bmad-output/implementation-artifacts/deferred-work.md` → `deferred-work.md` (unchanged)

### Archived v6 Tracking Sources (`_bmad-output/initiative-rel-gastos-organizze/archive-v6/`)

- `planning-artifacts/epics.md` → `archive-v6/epics.md` (unchanged)
- `implementation-artifacts/sprint-status.yaml` → `archive-v6/sprint-status.yaml` (unchanged)

### Ticket Tree & Story Plans

| v6 Story File | v7 Epic & Entry | v7 Plan Path | Status | Baseline Revision |
|---|---|---|---|---|
| `1-1-configuracao-da-base-e-tabela-de-transacoes.md` | `epic-captura-instantanea-de-gastos` (`id = 1`) | `tickets/epic-captura-instantanea-de-gastos/tickets/story-configuracao-da-base-e-tabela-de-transacoes-plan.md` | `done` | `fa9f16f7f7b51a1bdb18bd171052d828722f50e2` |
| `1-2-criacao-do-webhook-autenticado-api-ios.md` | `epic-captura-instantanea-de-gastos` (`id = 2`) | `tickets/epic-captura-instantanea-de-gastos/tickets/story-criacao-do-webhook-autenticado-api-ios-plan.md` | `done` | `6829ada2f16e8d31ff543b06b04a994bcc23071f` |
| `2-1-sincronizacao-com-a-api-do-organizze.md` | `epic-sincronizacao-e-conciliacao-com-o-organizze` (`id = 1`) | `tickets/epic-sincronizacao-e-conciliacao-com-o-organizze/tickets/story-sincronizacao-com-a-api-do-organizze-plan.md` | `done` | `6829ada2f16e8d31ff543b06b04a994bcc23071f` |
| `2-2-algoritmo-de-conciliacao-e-deduplicacao-anti-duplicidade.md` | `epic-sincronizacao-e-conciliacao-com-o-organizze` (`id = 2`) | `tickets/epic-sincronizacao-e-conciliacao-com-o-organizze/tickets/story-algoritmo-de-conciliacao-e-deduplicacao-anti-duplicidade-plan.md` | `done` | `335b535dec869ae167ccc554e71a782cf44499f7` |
| `3-1-leitura-de-metas-e-limites.md` | `epic-inteligencia-financeira-e-relatorio-matinal` (`id = 1`) | `tickets/epic-inteligencia-financeira-e-relatorio-matinal/tickets/story-leitura-de-metas-e-limites-plan.md` | `done` | `335b535dec869ae167ccc554e71a782cf44499f7` |
| `3-2-algoritmo-de-inteligencia-burn-rate-e-projecao.md` | `epic-inteligencia-financeira-e-relatorio-matinal` (`id = 2`) | `tickets/epic-inteligencia-financeira-e-relatorio-matinal/tickets/story-algoritmo-de-inteligencia-burn-rate-e-projecao-plan.md` | `done` | `335b535dec869ae167ccc554e71a782cf44499f7` |
| `3-3-grafico-textual-e-disparo-via-telegram.md` | `epic-inteligencia-financeira-e-relatorio-matinal` (`id = 3`) | `tickets/epic-inteligencia-financeira-e-relatorio-matinal/tickets/story-grafico-textual-e-disparo-via-telegram-plan.md` | `done` | `335b535dec869ae167ccc554e71a782cf44499f7` |
| `4-1-deploy-do-banco-de-dados-postgresql-no-railway.md` | `epic-implantacao-e-operacao-go-live` (`id = 1`) | `tickets/epic-implantacao-e-operacao-go-live/tickets/story-deploy-do-banco-de-dados-postgresql-no-railway-plan.md` | `done` | *(missing — v6 recorded `"latest"`)* |
| `4-2-deploy-da-api-fastapi-no-railway-via-docker.md` | `epic-implantacao-e-operacao-go-live` (`id = 2`) | `tickets/epic-implantacao-e-operacao-go-live/tickets/story-deploy-da-api-fastapi-no-railway-via-docker-plan.md` | `done` | *(missing — v6 recorded `"latest"`)* |
| `4-3-configuracao-do-atalho-no-ios-apple-wallet.md` | `epic-implantacao-e-operacao-go-live` (`id = 3`) | `tickets/epic-implantacao-e-operacao-go-live/tickets/story-configuracao-do-atalho-no-ios-apple-wallet-plan.md` | `done` | `f7ead9d22e30e251a3ea4e8ddbef3526c353a7ec` |
| `4-4-agendamento-das-rotinas-cron.md` | `epic-implantacao-e-operacao-go-live` (`id = 4`) | `tickets/epic-implantacao-e-operacao-go-live/tickets/story-agendamento-das-rotinas-cron-plan.md` | `done` | `61115f3bbd9c6351b446f86b00b65de893434e24` |
| `spec-pagina-limites-mensais.md` | `backlog` (`story-pagina-limites-mensais`) | `_bmad-output/backlog/story-pagina-limites-mensais-plan.md` (+ leaf `story-pagina-limites-mensais.md`) | `done` | `b83cd4eb096dd27f1382de698b92cd1d6fdc9eed` |

### Files Left in Place

- `_bmad-output/project-context.md` — `bmad-project-context` offers to absorb it into `AGENTS.md`.
- `_bmad-output/scratch_diff.txt` — not recognized by migration; left in place (user's call to keep or remove).
- `_bmad-output/scratch_diff_3_3.txt` — not recognized by migration; left in place (user's call to keep or remove).

### Configuration Changes

- Set `active_initiative = "initiative-rel-gastos-organizze"` under `[core]` in `_bmad/custom/config.user.toml`.

### External References Outside `_bmad-output/` and `_bmad/`

- None found.

## Verification Checklist

1. **PASS** — Every file from the v6 source folders (`planning-artifacts/`, `implementation-artifacts/`, `brainstorming/`) is now under `_bmad-output/initiative-rel-gastos-organizze/` (including `archive-v6/`), `_bmad-output/backlog/`, or listed as left in place (`project-context.md`, `scratch_diff.txt`, `scratch_diff_3_3.txt`).
2. **PASS** — Every moved document folder kept its files and holds a main file matching its folder name (`prd-v1/prd-v1.md`, `product-brief/product-brief.md`, `architecture-rel-gastos-organizze/architecture-rel-gastos-organizze.md`, `implementation-readiness-report-2026-06-23/implementation-readiness-report-2026-06-23.md`, `brainstorming-session-2026-06-07-10-00-00/brainstorming-session-2026-06-07-10-00-00.md`). `initiative-rel-gastos-organizze/`, `backlog/`, and `archive/` (with `.gitkeep`) exist.
3. **PASS** — No competing dated/numbered versions of the same document existed; single versions preserved under their own folder names.
4. **PASS** — `uv run _bmad/method/scripts/tickets.py --project-root . status _bmad-output/initiative-rel-gastos-organizze` exited 0 (`counts: {total: 11, done: 11}`, 4 epics all `done`); `status _bmad-output/backlog` exited 0 (`counts: {total: 1, done: 1}`).
5. **PASS** — All 11 epic stories exist as `[[entry]]` records joined to their `story-*-plan.md` files (no epic story leaf files written); standalone `spec-pagina-limites-mensais.md` migrated as `backlog/story-pagina-limites-mensais.md` + `story-pagina-limites-mensais-plan.md`. Verified via `tickets.py find`.
6. **PASS** — Every plan has a build `type` (`feature` or `chore`) and `status: done`; supported `baseline_revision` SHAs preserved, and missing baselines for stories `4-1` and `4-2` (v6 value `"latest"`) disclosed without fabricating revisions.
7. **PASS** — Every epic `covers` id (`R1`..`R16`) matches a line in `initiative-rel-gastos-organizze.md`, every entry `covers` id matches a line in its epic's Requirements, and all 9 FRs + 7 NFRs have covering entries.
8. **PASS** — N/A (no 6.13 pre-release `spec-<slug>/spec-<slug>.md` folders existed).
9. **PASS** — Zero stale `planning-artifacts/` or `implementation-artifacts/` references remain in live files outside `archive-v6/`, `archive/`, and `migration-v6-v7/`; all rewritten paths resolve to existing files.
10. **PASS** — `_bmad/custom/config.user.toml` sets `active_initiative = "initiative-rel-gastos-organizze"` under `[core]`, and `core.output_folder` resolves to `{project-root}/_bmad-output`.
11. **PASS** — No module config key pointed inside `planning-artifacts/` (`modules.tea.test_artifacts` points to `{project-root}/_bmad-output/test-artifacts`).
12. **PASS** — Store remains in the existing repository (`monorepo`), no duplicate git tracking, and `setup.py --status` reports `current: true`.
13. **PASS** — `.v6-v7-migration-backup-20261201-2126/` contains full pre-migration `_bmad/` and `_bmad-output/` (26 files), protected by `.gitignore` (`*`), and excluded from all commits.
14. **PASS** — This plan records all questions, answers, reasons, backup path, move map, missing baselines, files left in place, and every checklist result.
