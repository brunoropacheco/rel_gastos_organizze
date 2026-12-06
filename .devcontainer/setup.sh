#!/usr/bin/env bash
set -euo pipefail

# Instala o Antigravity CLI somente quando ainda não estiver disponível.
if ! command -v agy >/dev/null 2>&1 && [[ ! -x "$HOME/.local/bin/agy" ]]; then
  installer="$(mktemp)"
  trap 'rm -f "$installer"' EXIT
  curl --fail --location --silent --show-error \
    https://antigravity.google/cli/install.sh \
    --output "$installer"
  bash "$installer"
fi

export PATH="$HOME/.local/bin:$PATH"
if ! command -v agy >/dev/null 2>&1; then
  echo "Falha ao instalar o Antigravity CLI (agy)." >&2
  exit 1
fi

# O BMAD já está versionado neste repositório; apenas confirma sua presença.
if [[ ! -f "_bmad/config.toml" || ! -f ".agents/skills/bmad/SKILL.md" ]]; then
  echo "A instalação do BMAD esperada não foi encontrada no checkout." >&2
  exit 1
fi

# Prepara dependências de desenvolvimento em um ambiente virtual local.
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"

echo "Ambiente Codespaces pronto: Antigravity CLI e BMAD disponíveis."
echo "Para usar o projeto: source .venv/bin/activate"
