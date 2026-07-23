#!/bin/zsh
set -euo pipefail

WORKBENCH_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$WORKBENCH_DIR"

WORKBENCH_URL="http://127.0.0.1:8765"
HEALTH_URL="$WORKBENCH_URL/api/health"

HEALTH_RESPONSE="$(curl --silent --max-time 1 "$HEALTH_URL" 2>/dev/null || true)"
HOME_RESPONSE="$(curl --silent --max-time 1 "$WORKBENCH_URL/" 2>/dev/null || true)"
if [[ "$HEALTH_RESPONSE" == *'"service":"pdf-translate-workbench"'* ]] \
  || [[ "$HOME_RESPONSE" == *"<title>PDF Translate Workbench</title>"* ]]; then
  echo "PDF Translate Workbench 已在运行，正在打开现有工作台。"
  open "$WORKBENCH_URL"
  exit 0
fi

if lsof -nP -iTCP:8765 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "无法启动：端口 8765 正被其他程序占用。"
  echo "请先关闭占用该端口的程序，然后重新启动工作台。"
  exit 1
fi

"$WORKBENCH_DIR/.venv/bin/python" -m uvicorn pdf_translate_workbench.app:app --host 127.0.0.1 --port 8765 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT INT TERM HUP

for _ in {1..20}; do
  if curl --fail --silent "$WORKBENCH_URL/" >/dev/null; then
    break
  fi
  sleep 0.25
done

open "$WORKBENCH_URL"
wait "$SERVER_PID"
