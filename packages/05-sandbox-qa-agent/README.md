# Sandboxed QA agent

## Can a proposed diff choose what runs on the host?

POST /review accepts a diff string as data, checks paths and private-key markers, and returns a digest. An accepted diff triggers the shipped regression fixture. POST /run executes the same fixed suite and returns its exit status, output and source digest. A passing response describes the fixture. It does not certify a patch.

**Path:** diff → policy check → fixed subprocess → evidence.

Run `python bench/run_all.py` from the root. The local suite checks evidence and a denied .env change. [Results](../../artifacts/portfolio-bench.json)

The [repository runner](run_repo.py) accepts a local checkout or a public GitHub URL, then launches a disposable pytest container with no network, a read-only checkout, dropped capabilities, and CPU, memory and process limits. A [local fixture run](../../artifacts/qa-run.json) and [public GitHub clone run](../../artifacts/qa-public-run.json) passed on Oracle ARM. The latest replay checked out commit `0b34daf` and ran one test.

**Phase 2:** a protected remote job API, repository-specific dependency installation and permission-scoped PR reporting. The container uses the host's Docker daemon through the CLI and is intended for an operator running trusted portfolio checks.
