#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env && -f .migration.env ]] || { echo 'Provision the private environment before releasing'; exit 1; }
exec 8>.release.lock
flock -n 8 || { echo 'Another product release is running'; exit 1; }
compose=(docker compose -p product-studio -f compose.yml)
"${compose[@]}" config --quiet
previous="$(docker inspect --format '{{.Image}}' product-studio-studio-1 2>/dev/null || true)"
if [[ -n "$previous" ]] && docker image inspect "$previous" >/dev/null 2>&1; then
  docker tag "$previous" agentic-product-studio:rollback
else
  previous=""
fi
"${compose[@]}" build
python3 ops/scan.py
# Runtime code rollback never reverses a schema migration. Only additive migrations
# are eligible for this automated path; review migrations before merging.
bash ../ops/backup-db.sh
bash ops/migrate.sh
if ! "${compose[@]}" up -d --wait --wait-timeout 90; then
  if [[ -n "$previous" ]]; then
    docker tag agentic-product-studio:rollback agentic-product-studio:local
    "${compose[@]}" up -d --wait --wait-timeout 90
  fi
  exit 1
fi
echo 'Product studio released; database health check passed.'
