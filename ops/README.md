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
