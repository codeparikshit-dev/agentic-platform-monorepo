#!/usr/bin/env bash
set -euo pipefail
archive="${1:?Pass a private backup archive}"
container="${DEPLOY_PROJECT:-portfolio-smoke-y2jmzv}-postgres-1"
probe="restore_check_$(date -u +%Y%m%d%H%M%S)_$$"
docker exec "$container" createdb -U postgres "$probe"
trap 'docker exec "$container" dropdb -U postgres "$probe"' EXIT
docker exec -i "$container" pg_restore -U postgres -d "$probe" --exit-on-error --no-owner < "$archive"
docker exec "$container" psql -U postgres -d "$probe" -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema')"
echo "Restore completed; disposable database will be dropped."
