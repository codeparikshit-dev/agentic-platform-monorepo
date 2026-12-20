#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Migration credentials never enter the long-running web container.
docker run --rm --network portfolio-smoke-y2jmzv_default --env-file .env --env-file .migration.env \
  --read-only --tmpfs /tmp:rw,size=64m --cap-drop ALL --security-opt no-new-privileges:true \
  agentic-product-studio:local python manage.py migrate --noinput
