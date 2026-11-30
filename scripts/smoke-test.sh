#!/usr/bin/env bash
# Smoke test: o serviço está de pé e respondendo certo?
# Uso: scripts/smoke-test.sh http://127.0.0.1:8000
set -euo pipefail

BASE_URL="${1:?uso: $0 <url-base>}"
CURL=(curl --fail --silent --show-error --max-time 5
      --retry 20 --retry-delay 2 --retry-all-errors)

echo "-> GET ${BASE_URL}/health"
"${CURL[@]}" "${BASE_URL}/health" > /dev/null

echo "-> GET ${BASE_URL}/ready"
"${CURL[@]}" "${BASE_URL}/ready" > /dev/null

echo "-> GET ${BASE_URL}/ (página inicial)"
"${CURL[@]}" "${BASE_URL}/" > /dev/null

echo "-> GET ${BASE_URL}/api/converter?valor=100&de=c&para=f (espera 212)"
if ! "${CURL[@]}" "${BASE_URL}/api/converter?valor=100&de=c&para=f" | jq -e '.resultado == 212' > /dev/null; then
  echo "x a conversão não devolveu 212" >&2
  exit 1
fi

echo "-> GET ${BASE_URL}/info"
"${CURL[@]}" "${BASE_URL}/info"
echo
echo "ok: smoke test passou"
