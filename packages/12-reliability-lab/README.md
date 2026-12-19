# AI Platform Reliability & Incident Lab

`python packages/12-reliability-lab/run.py` starts an ephemeral loopback HTTP server and writes a replayable incident trace to `artifacts/reliability-drill.json`. Two isolated faults exercise an availability SLO and a 200 ms latency SLO, detection, a rollback/degraded-mode action, and recovery. The JSON records real HTTP status codes and wall-clock latency for every request, plus failed requests and detection/recovery in request counts.

`python packages/12-reliability-lab/restore.py --project <compose-project>` dumps only the synthetic `feedback_eval` schema and restores it into a disposable `postgres:16` container with no network. The [ARM artifact](../../artifacts/restore-drill.json) records 20 source/restored cases, matching row fingerprints and 1.89 s elapsed. The container is stopped in a `finally` block. This tests a small schema restore, not a full production backup or RPO/RTO promise.

The HTTP drill is an isolated fault server, not an outage on the Oracle VM. The provider case models a safe degraded response after a remote outage; the database case models a slow database response and rolls back a candidate. It does not prove real alert delivery, on-call handling, or OpenTelemetry collection. No production traffic is touched.
