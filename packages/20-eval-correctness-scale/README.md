# Evaluation Correctness at Scale

Can late labels and metric revisions be recomputed without changing tenant boundaries or losing exact counts? [The disposable PostgreSQL drill](run.py) loads one million synthetic events into four day partitions, writes 10,000 late labels and computes two threshold versions. It recomputes every rollup and compares the derived rows against a fresh raw aggregation.

## Verified on Oracle ARM

The [measured artifact](../../artifacts/eval-scale.json) reports zero raw-versus-derived mismatches and a 1,000-count change from late labels. It verified that a day-filtered query scanned one of four partitions and that tenant deletion left zero matching raw, label and rollup rows. The run measured 30 single-query `psql` round trips: 139.7 ms p50, 148.67 ms p95. Those values include `docker compose exec` and `psql` startup, so they are not server-side SQL latency. The initial rollup took 863.93 ms and a full recompute took 900.91 ms on this host.

## Replay

From the root of the ARM checkout, with its private PostgreSQL Compose service running:

```sh
python3 packages/20-eval-correctness-scale/run.py --project portfolio-smoke-y2jmzv
```

The script creates a random disposable schema, writes `artifacts/eval-scale.json`, and drops the schema in `finally`. It requires a privileged test database connection inside the Compose container and must not be run against production data.

## Scope

The data and labels are deterministic synthetic rows. This test establishes exactness, partition pruning and tenant deletion for one PostgreSQL instance. It does not establish distributed ingestion throughput, reviewer quality or a production retention policy. No model API was called.
