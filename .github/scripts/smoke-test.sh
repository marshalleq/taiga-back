#!/usr/bin/env bash
# Starts the built image against a real Postgres, runs its own entrypoint
# (migrations + initial data), and checks the API actually answers.
set -euo pipefail
image=$1
net=smoke-back
cleanup() {
  docker rm -f smoke-back-app smoke-back-db >/dev/null 2>&1 || true
  docker network rm "$net" >/dev/null 2>&1 || true
}
trap 'docker logs smoke-back-db 2>&1 | tail -15; docker logs smoke-back-app 2>&1 | tail -40; cleanup' EXIT
cleanup
docker network create "$net" >/dev/null
docker run -d --name smoke-back-db --network "$net" \
  -e POSTGRES_USER=taiga -e POSTGRES_PASSWORD=smoke -e POSTGRES_DB=taiga \
  postgres:17-alpine >/dev/null
for _ in $(seq 1 30); do
  docker exec smoke-back-db pg_isready -U taiga >/dev/null 2>&1 && break
  sleep 1
done
docker exec smoke-back-db pg_isready -U taiga >/dev/null 2>&1 || { echo "FAILED: Postgres did not start"; exit 1; }

docker run -d --name smoke-back-app --network "$net" -p 127.0.0.1:18000:8000 \
  -e POSTGRES_DB=taiga -e POSTGRES_USER=taiga -e POSTGRES_PASSWORD=smoke -e POSTGRES_HOST=smoke-back-db \
  -e TAIGA_SECRET_KEY=smoke-test-key \
  -e TAIGA_SITES_SCHEME=http -e TAIGA_SITES_DOMAIN=localhost \
  -e CELERY_ENABLED=False \
  "$image" >/dev/null

base=http://127.0.0.1:18000
curl -s -o /dev/null --retry 40 --retry-delay 2 --retry-all-errors "$base/api/v1/"

got=$(curl -s -o /dev/null -w '%{http_code}' "$base/api/v1/")
[ "$got" = "200" ] || { echo "FAILED: /api/v1/ returned $got, expected 200"; exit 1; }
echo "Smoke test passed"
