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

## Private production profile

Provision independent random REVENUE_DELEGATION_KEY and REPLAY_DELEGATION_KEY values of at least 32 bytes in the VM environment. Compose strips GATEWAY_JWT_SECRET from the nine application services. Only identity verifies the operator-issued HS256 credentials and grants 30-second billing read/issue tokens after checking both the caller's role and a service credential. The private verifier depends on Docker DNS and internal HTTP. External federation, TLS between services and shared limits remain separate requirements. The local development profile retains shared tokens.

The production PostgreSQL image runs as postgres (UID 999). Check volume ownership before upgrades. The ARM trial restored a logical dump into an isolated instance of the new image. The Trivy rescan still reports CVE-2026-6653 in Debian libxml2. Keep database access private and do not accept untrusted XML. Run ops/scan-images.py with --trivy pointing to the local binary for an inventory. Entries with error have no valid scan.

From the release directory run python3 ops/verify-production.py to execute a synthetic credit and 240 authenticated status reads. Use ops/backup-offhost.ps1 on the designated Windows account with SSH access. The local DPAPI archive requires the same Windows profile for recovery. The daily task depends on this PC being available. The off-host drill streamed decrypted bytes over SSH to verify-restore.sh /dev/stdin. This covers the database only. Provision roles, secrets and model assets separately in a full rebuild.

## Runtime image maintenance

Qdrant serves its API without the optional static dashboard. The production overrides pin the Qdrant and Ollama base digests and apply distribution updates at build time. The deployment preflight renders the private configuration in memory and rejects unexpected public ports, missing restart policies, duplicate delegation credentials or a signing secret in any application container. Install the reviewed deploy script outside the checkout when updating the systemd runner. The timer does not replace its own script.
