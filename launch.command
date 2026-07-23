#!/bin/zsh
set -euo pipefail

WORKBENCH_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$WORKBENCH_DIR"

"$WORKBENCH_DIR/.venv/bin/python" -m uvicorn pdf_translate_workbench.app:app --host 127.0.0.1 --port 8765 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT INT TERM HUP

for _ in {1..20}; do
  if curl --fail --silent http://127.0.0.1:8765/ >/dev/null; then
    break
  fi
  sleep 0.25
done

open http://127.0.0.1:8765
wait "$SERVER_PID"
