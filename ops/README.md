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

The original backups were on the same disk as the live database. Subsequent Windows DPAPI off-host replication and database restore checks are described below; recovery after total VM loss remains unverified. Archives need storage monitoring and an agreed retention policy. The rollback path rebuilds prior code; it does not roll back schema or data migrations or guarantee immutable image recovery. CI includes prompt regression and the new product PostgreSQL suite, not full production integration coverage. Remaining image findings, external identity, alert delivery and sustained load/SLO verification remain release blockers for unrestricted public multi-tenant customer traffic. Keep the original action APIs private until those are resolved. A healthy Docker container alone is not proof of production readiness.

## Private production profile

Provision independent random REVENUE_DELEGATION_KEY and REPLAY_DELEGATION_KEY values of at least 32 bytes in the VM environment. Compose strips GATEWAY_JWT_SECRET from the nine application services. Only identity verifies the operator-issued HS256 credentials and grants 30-second billing read/issue tokens after checking both the caller's role and a service credential. The private verifier depends on Docker DNS and internal HTTP. External federation, TLS between services and shared limits remain separate requirements. The local development profile retains shared tokens.

The production PostgreSQL image runs as postgres (UID 999). Check volume ownership before upgrades. The ARM trial restored a logical dump into an isolated instance of the new image. The previous Debian PostgreSQL image included CVE-2026-6653. The replacement builds the same PostgreSQL 16.16 release from checksum-verified source without XML, XSLT or LLVM JIT. It retains ICU, SSL, LZ4, Zstandard and the Debian socket path. Do not use this image for clusters needing XML or omitted extensions. Keep database access private and do not accept untrusted XML. Run ops/scan-images.py with --trivy pointing to the local binary for an inventory. Entries with error have no valid scan.

From the release directory run python3 ops/verify-production.py to execute a synthetic credit and 240 authenticated status reads. Use ops/backup-offhost.ps1 on the designated Windows account with SSH access. The local DPAPI archive requires the same Windows profile for recovery. The daily task depends on this PC being available. The off-host drill streamed decrypted bytes over SSH to verify-restore.sh /dev/stdin. This covers the database only. Provision roles, secrets and model assets separately in a full rebuild.

## Runtime image maintenance

Qdrant serves its API without the optional static dashboard. The production overrides pin the Qdrant and Ollama base digests and apply distribution updates at build time. The deployment preflight renders the private configuration in memory and rejects unexpected public ports, missing restart policies, duplicate delegation credentials or a signing secret in any application container. Install the reviewed deploy script outside the checkout when updating the systemd runner. The timer does not replace its own script.

### ARM candidate checks

The Node runtime installs musl, GCC runtime libraries, certificates and Alpine release metadata into a dedicated root. BusyBox and npm stay in the builder. LiteLLM uses four matching Wolfi packages at 2.44-r38. The Ollama server uses the upstream 0.40.16 source revision, Go 1.27.5 and x/net v0.64.0 alongside the matching upstream native libraries.

Run these commands on the deployment host from the release checkout. The physical copy check assumes a small single-tablespace cluster and temporarily uses a 512 MiB memory filesystem. Run during a quiet window because it compares ledger counts.

```sh
docker compose -p portfolio-smoke-y2jmzv -f docker-compose.yml -f compose.production.yml build postgres revenue litellm ollama
bash ops/check-postgres-image.sh agentic-pg:verified
python3 ops/verify-production.py
python3 ops/scan-images.py --trivy /path/to/trivy --gate --output ~/release-images.json
```

Run the last two commands after the rollout. The scanner exits unsuccessfully for missing evidence, critical findings or high findings with a published fix. High findings with no published fix remain in the report. When a tag has moved, --reuse-unavailable permits only a previously scanned matching image ID less than 24 hours old. Review the cached flag and scan time. Reports belong outside the public site.

The production profile expects the configured Ollama model to exist in the persistent volume. For a new volume, start Ollama alone and pull the configured model before bringing up the full production stack. Compose waits for the model to be present and for LiteLLM to respond. The proxy health check also requires LiteLLM. These checks do not generate text. Use the authenticated workflow to test generation.

## Product Studio release

The five initial products share a separate Django service and private `studio` schema inside the backed-up `platform` database. The `products` path has its own image scan, migration credentials, health gate and PostgreSQL tests. Caddy exposes its session-authenticated interface under `/products/`; the original platform APIs remain private. Product runtime files trigger `products/ops/release.sh`, while product-only changes do not rebuild the existing six services. See [the product release boundary](../products/README.md). The script installed outside the checkout must be refreshed after changes to `deploy-vm.sh`.
