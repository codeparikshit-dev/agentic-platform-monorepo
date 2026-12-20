#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Isolated short-lived database container; never touches the production cluster.
name="studio-test-$$"
network="studio-test-$$"
cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; docker network rm "$network" >/dev/null 2>&1 || true; }
trap cleanup EXIT
docker network create --internal "$network" >/dev/null
docker run -d --name "$name" --network "$network" --tmpfs /var/lib/postgresql/data:size=512m --memory 768m \
  -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16-alpine >/dev/null
for i in {1..30}; do docker exec "$name" pg_isready -U postgres >/dev/null 2>&1 && break; sleep 1; done
docker run --rm --network "$network" --cap-drop ALL --security-opt no-new-privileges:true \
  -e PRODUCT_SECRET_KEY=isolated-test-only -e PRODUCT_DEBUG=1 -e PRODUCT_TEST_DATABASE=1 -e PRODUCT_DB_HOST="$name" \
  -e PRODUCT_DB_NAME=postgres -e PRODUCT_DB_USER=postgres -e PRODUCT_DB_PASSWORD=unused \
  agentic-product-studio:local python manage.py test studio --verbosity 2
