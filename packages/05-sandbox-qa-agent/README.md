# Sandboxed QA scaffold

## Can a proposed diff choose what runs on the host?

POST /review accepts a diff string as data, checks paths and private-key markers, and returns a digest. An accepted diff triggers the shipped regression fixture. POST /run executes the same fixed suite and returns its exit status, output and source digest. A passing response describes the fixture. It does not certify a patch.

**Path:** diff → policy check → fixed subprocess → evidence.

Run `python bench/run_all.py` from the root. The local suite checks evidence and a denied .env change. [Results](../../artifacts/portfolio-bench.json)

**Phase 2:** separate ephemeral per-job containers, verified checkout artifacts and permission-scoped PR reporting. Container isolation settings have not been tested on this host.
