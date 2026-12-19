# AI Platform Reliability & Incident Lab

`python packages/12-reliability-lab/run.py` starts an ephemeral loopback HTTP server and writes a replayable incident trace to `artifacts/reliability-drill.json`. Two isolated faults exercise an availability SLO and a 200 ms latency SLO, detection, a rollback/degraded-mode action, and recovery. The JSON records real HTTP status codes and wall-clock latency for every request, plus failed requests and detection/recovery in request counts.

This is an isolated HTTP fault server, not an outage on the Oracle VM. The provider case models a safe degraded response after a remote outage; the database case models a slow database response and rolls back a candidate. It does not prove real alert delivery, on-call handling, backups, or restore time. The next drill should use a disposable PostgreSQL volume, a backup and restore checksum, and actual OpenTelemetry data. No production traffic is touched.
