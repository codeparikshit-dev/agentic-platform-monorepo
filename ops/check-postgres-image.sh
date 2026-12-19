#!/usr/bin/env bash
# Check a same-major ARM replacement against a disposable physical copy, including roles.
set -euo pipefail
src="${DEPLOY_PROJECT:-portfolio-smoke-y2jmzv}-postgres-1"
candidate="${1:?Provide a candidate image}"
test_db="pg-recovery-$$"
sql() { docker exec "$1" psql -X -v ON_ERROR_STOP=1 -U postgres -d platform -Atc "$2"; }
snapshot="SELECT current_setting('server_version_num'), datcollate, datctype, (SELECT count(*) FROM billing.ledger), (SELECT count(*) FROM pg_roles) FROM pg_database WHERE datname='platform'"
before=$(sql "$src" "$snapshot")
docker run --rm -d --name "$test_db" --network none --memory 1g \
  --tmpfs /var/lib/postgresql/data:uid=999,gid=999,mode=0700,size=512m \
  --entrypoint sleep "$candidate" 600 >/dev/null
trap 'docker stop -t 2 "$test_db" >/dev/null' EXIT
docker exec "$src" pg_basebackup -U postgres -D - -Ft -X fetch -c fast |
  docker exec -i "$test_db" tar -xf - -C /var/lib/postgresql/data
docker exec "$test_db" pg_ctl -D /var/lib/postgresql/data -l /tmp/check.log -w start ||
  { docker exec "$test_db" tail -20 /tmp/check.log; exit 1; }
after=$(sql "$test_db" "$snapshot")
[[ "$before" == "$after" ]] || { echo "Snapshot changed, investigate before deploying"; exit 1; }
docker exec "$test_db" createdb -U postgres logical_check
docker exec "$test_db" pg_dump -U postgres -d platform -Fc |
  docker exec -i "$test_db" pg_restore --exit-on-error -U postgres -d logical_check
restored=$(docker exec "$test_db" psql -X -U postgres -d logical_check -Atc "select count(*) from billing.ledger")
[[ "$restored" == "$(sql "$test_db" "select count(*) from billing.ledger")" ]]
docker exec "$test_db" pg_ctl -D /var/lib/postgresql/data -w stop
echo "Verified version, locale, ledger and roles $after"
