#!/bin/zsh
set -euo pipefail

WORKBENCH_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$WORKBENCH_DIR"

exec "$WORKBENCH_DIR/.venv/bin/python" -m pdf_translate_workbench.launcher
