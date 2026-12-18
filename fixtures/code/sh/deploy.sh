#!/usr/bin/env bash
# Deploy the worker, then wait for the health endpoint to answer.
set -euo pipefail
REGION="${REGION:-ap-south-1}"
deploy() { ./bin/worker deploy --region "$REGION"; }
wait_for_health() { until curl -fsS localhost:8080/health; do sleep 2; done; }
deploy
wait_for_health
