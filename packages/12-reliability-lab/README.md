# AI Platform Reliability & Incident Lab

`python packages/12-reliability-lab/run.py` writes a replayable incident trace to `artifacts/reliability-drill.json`. Two isolated faults exercise an availability SLO and a 200 ms latency SLO, detection, a rollback/degraded-mode action, and recovery. The JSON records every request and computes failed requests and detection/recovery in request counts.

This is a deterministic simulator, not an outage on the Oracle VM. The provider case models a safe degraded response after a remote outage; the database case rolls back a slow candidate. It does not prove real alert delivery, on-call handling, backups, or restore time. The next drill should use a disposable PostgreSQL volume, a backup and restore checksum, and actual OpenTelemetry data. No production traffic is touched.
