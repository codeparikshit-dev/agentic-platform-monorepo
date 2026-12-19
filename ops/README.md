# Oracle ARM release path

The public `main` branch is the release source. The VM has a separate Git checkout at `/home/ubuntu/agentic-platform-release` with a private, untracked `.env` (mode 0600). A copy of the deploy script lives outside the checkout at `/home/ubuntu/agentic-platform-deploy.sh` so Git cannot replace a script while it runs. It fetches `main`, requires a fast-forward, validates Compose, rebuilds the private services when runtime files change, verifies six core Docker health checks, then copies static portfolio files. Docs and lab-only commits leave the running containers in place. A failed Compose update rolls back the checkout and tries to restore the prior images. The script never prints the environment file.

```sh
cd /home/ubuntu/agentic-platform-release
DEPLOY_ROOT=$PWD bash /home/ubuntu/agentic-platform-deploy.sh --check
DEPLOY_ROOT=$PWD bash /home/ubuntu/agentic-platform-deploy.sh --deploy
systemctl status agentic-platform-deploy.timer
journalctl -u agentic-platform-deploy.service -n 100 --no-pager
```

The systemd timer checks every ten minutes. GitHub's required `regression` check gates merges to `main`; the VM pulls, so no SSH private key is stored in GitHub. Static pages remain public through Caddy; action APIs stay on loopback. This is a single-VM deployment. Backups, external identity issuance, shared rate limits and production SLO alerting still need separate operational verification.

Projects 18–20 are reproducible labs, not long-running services: kind is removed after the operator test, Colab hosts the T4 benchmark, and the million-row eval script drops its temporary database schema. The live health feed covers the six core APIs only.

## Recovery verification and remaining release limits

On 2026-12-19 a private custom-format PostgreSQL backup was restored successfully into a disposable database on the VM (21 application tables), then the test database was dropped. A daily systemd backup timer writes mode-0600 archives under `/home/ubuntu/agentic-platform-backups`; runtime updates also take a backup first. Supporting identity, evaluation and speech containers now restart unless explicitly stopped. No production database was replaced during the drill.

These backups are on the same disk as the live database. Off-host backup replication and recovery after total VM loss remain unverified. Archives need storage monitoring and an agreed retention policy. The rollback path rebuilds prior code; it does not roll back schema or data migrations or guarantee immutable image recovery. Current CI is a prompt regression gate, not full production integration coverage. Shared signing authority, remaining image findings, external identity, alert delivery and load/SLO verification remain release blockers for public multi-tenant customer traffic. Keep action APIs private until those are resolved. A healthy Docker container alone is not proof of production readiness.
