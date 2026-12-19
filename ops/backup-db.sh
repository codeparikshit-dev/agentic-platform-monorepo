#!/usr/bin/env bash
set -euo pipefail
umask 077
project="${DEPLOY_PROJECT:-portfolio-smoke-y2jmzv}"
destination="${BACKUP_DIR:-/home/ubuntu/agentic-platform-backups}"
mkdir -p "$destination"
chmod 700 "$destination"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
archive="$destination/platform-$stamp.dump"
docker exec "$project-postgres-1" pg_dump -U postgres -d platform -Fc > "$archive.partial"
docker exec -i "$project-postgres-1" pg_restore --list < "$archive.partial" >/dev/null
mv "$archive.partial" "$archive"
sha256sum "$archive" > "$archive.sha256"
echo "Validated local backup: $archive"
