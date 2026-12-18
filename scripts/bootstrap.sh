#!/usr/bin/env bash
# One command from a fresh Codespace to a table of numbers, with no model needed.
# Everything here runs offline except the pip install.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1/5 retrieval stack"
pip install -q -r requirements.txt

echo "== 2/5 synthetic vault with known answers"
python -m tools.make_vault_s --notes 200 --out tests/vault-s
python -m src.ingest --vault tests/vault-s --out corpus
python -m src.census --corpus corpus --json results/census.json

echo "== 3/5 stub model, so the agentic arms run before any download"
python -m tools.stub_llm --port 8099 &
STUB=$!
trap 'kill $STUB 2>/dev/null || true' EXIT
sleep 1
export VERBATIM_LLM_URL=http://127.0.0.1:8099/v1

echo "== 4/5 every arm this machine can run"
python -m src.matrix --corpus corpus --questions tests/vault-s-questions.yaml

echo "== 5/5 the results page"
python -m src.report
echo "open results/report.html"
