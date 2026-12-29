#!/usr/bin/env bash
# One-shot bootstrap (Unix): venv, model pull, OpenCode config, adapter in background.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
MODEL="${MODEL:-qwen2.5-coder:7b}"
PORT="${ADAPTER_PORT:-11435}"

command -v python3 >/dev/null || { echo "python3 required"; exit 1; }

if [[ ! -d .venv ]]; then python3 -m venv .venv; fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

if ! curl -sf "http://127.0.0.1:11434/api/tags" >/dev/null; then
  echo "Start Ollama first: https://ollama.com"
  exit 1
fi

if command -v ollama >/dev/null; then
  if ! curl -sf "http://127.0.0.1:11434/api/tags" | grep -q "\"name\":\"${MODEL}\""; then
    echo "Pulling $MODEL ..."
    ollama pull "$MODEL"
  fi
fi

[[ -f .env ]] || cp .env.example .env
python scripts/merge_opencode_config.py --model "$MODEL" --port "$PORT"

if curl -sf "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
  echo "Adapter already up on :${PORT}"
else
  nohup uvicorn app.main:app --host 127.0.0.1 --port "$PORT" >adapter.log 2>&1 &
  echo $! > .adapter.pid
  sleep 2
fi

echo "Adapter: http://127.0.0.1:${PORT}/health"
if command -v opencode >/dev/null; then
  exec opencode
else
  echo "Install OpenCode: npm i -g @opencode/cli  then run: opencode"
fi