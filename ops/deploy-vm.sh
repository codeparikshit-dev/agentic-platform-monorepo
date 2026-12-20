#!/usr/bin/env bash
# Pull approved main commits into the private Oracle checkout and update Compose.
set -euo pipefail

root="${DEPLOY_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
project="${DEPLOY_PROJECT:-portfolio-smoke-y2jmzv}"
site="${PORTFOLIO_SITE_DIR:-/opt/omni-stack/media/published/portfolio}"
mode="${1:---deploy}"
[[ "$mode" == "--check" || "$mode" == "--deploy" ]] || { echo "Usage: $0 [--check|--deploy]" >&2; exit 2; }
[[ -f "$root/.env" ]] || { echo "Missing private .env" >&2; exit 2; }
[[ -d "$root/.git" ]] || { echo "Release path must be a Git checkout" >&2; exit 2; }
[[ -z "$(git -C "$root" status --porcelain --untracked-files=no)" ]] || { echo "Tracked checkout is dirty" >&2; exit 2; }
exec 9>"$root/.deploy.lock"
flock -n 9 || { echo "Another deployment is running" >&2; exit 1; }

cd "$root"
previous="$(git rev-parse HEAD)"
git fetch --quiet origin main
target="$(git rev-parse FETCH_HEAD)"
git merge-base --is-ancestor "$previous" "$target" || { echo "Refusing non-forward deployment" >&2; exit 1; }
echo "current=$previous target=$target"
if [[ "$mode" == "--check" ]]; then
  python3 ops/check-boundary.py
  docker compose -p "$project" -f docker-compose.yml -f compose.production.yml -f compose.voice-omni.yml config --quiet
  exit 0
fi

compose=(docker compose -p "$project" -f docker-compose.yml -f compose.production.yml -f compose.voice-omni.yml)
services=(postgres ollama litellm qdrant sandbox billing revenue proxy triage qa spatial whisper firewall replay identity billing-identity evaluation)
rollout_started=false
rollback() {
  echo "Deployment failed; restoring $previous" >&2
  git reset --hard "$previous" >/dev/null
  if [[ "$rollout_started" == true ]]; then
    "${compose[@]}" up -d --build --wait "${services[@]}" || true
  fi
}
trap rollback ERR

if [[ "$target" != "$previous" ]]; then
  runtime_changes="$(git diff --name-only "$previous" "$target" -- . \
    ':!README.md' ':!ops/*.md' ':!ops/deploy-vm.sh' ':!artifacts' ':!public-portfolio' ':!experience-src' ':!products' ':!.github' \
    ':!packages/18-k8s-agent-operator' ':!packages/19-gpu-inference-capacity' \
    ':!packages/20-eval-correctness-scale')"
  product_changes="$(git diff --name-only "$previous" "$target" -- products)"
  git merge --ff-only --quiet FETCH_HEAD
  "${compose[@]}" config --quiet
  python3 ops/check-boundary.py
  if [[ -n "$runtime_changes" ]]; then
    bash "$root/ops/backup-db.sh"
    rollout_started=true
    "${compose[@]}" up -d --build --wait "${services[@]}"
  else
    echo "No Compose runtime changes; keeping healthy containers"
  fi
  if [[ -n "$product_changes" && -f "$root/products/.env" ]]; then
    bash "$root/products/ops/release.sh"
  fi
fi
for name in billing revenue proxy triage qa spatial; do
  health="$(docker inspect --format '{{.State.Health.Status}}' "$project-$name-1")"
  [[ "$health" == healthy ]] || { echo "$name is $health" >&2; false; }
done
mkdir -p "$site"
cp -a "$root/public-portfolio/." "$site/"
trap - ERR
echo "deployed=$(git rev-parse HEAD) core_health=6/6"
