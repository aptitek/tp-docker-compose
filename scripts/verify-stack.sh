#!/usr/bin/env bash
set -euo pipefail

BASE_URL="http://127.0.0.1:${CADDY_HTTP_PORT:-8080}"
MARKER="persist-check-$(date +%s)"

echo "1/4 Checking Compose service syntax..."
docker compose config >/dev/null

echo "2/4 Checking API health and readiness via Caddy..."
curl -fsS "${BASE_URL}/healthz" | jq -e '.status == "alive"' >/dev/null
curl -fsS "${BASE_URL}/readyz" | jq -e '.ready == true and .db_tcp == true and .secret_mounted == true' >/dev/null

echo "3/4 Checking PostgreSQL port is not published on host..."
pg_ports=""
pg_ports=$(docker compose port postgres 5432 2>/dev/null || true)
if [[ -n "${pg_ports}" ]]; then
  echo "FAIL: PostgreSQL port 5432 must remain internal, found: ${pg_ports}" >&2
  exit 1
fi

echo "4/4 Testing data persistence across docker compose down -> up..."
curl -fsS -X POST "${BASE_URL}/api/items" \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"${MARKER}\"}" >/dev/null

docker compose down
docker compose up -d

for ((i = 1; i <= 20; i++)); do
  if curl -fsS "${BASE_URL}/readyz" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

curl -fsS "${BASE_URL}/api/items" | jq -e --arg m "${MARKER}" '.items[] | select(.name == $m)' >/dev/null
echo "SUCCESS: Stack verified (healthy, Caddy routed, DB isolated, volume persisted)."
