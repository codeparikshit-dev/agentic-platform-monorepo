# AI Platform Deployment & SRE Control Plane

This lab exercises an actual private Compose deployment on Oracle ARM. A source-controlled overlay creates separate billing and inference candidates on loopback ports 8016 and 8017. The operator runs authenticated billing previews and local-model inference against stable and candidate services, records client-observed request traces in the evaluation API, and enforces route-specific latency and error gates. When a candidate fails, the runner stops that candidate and verifies the stable endpoint remains available. It never issues a credit. A healthy candidate must pass before it is left running privately.

Run after installing the [trace extension](../../bench/install_trace.py), installing the [preview-only billing role](../../bench/install_canary.py), and rebuilding `evaluation`:

```sh
python3 packages/15-sre-control-plane/run.py --project portfolio-smoke-y2jmzv
```

The [ARM result](../../artifacts/sre-canary.json) shows billing 503 and slow candidates blocked, an inference 503 candidate blocked, and healthy billing and inference candidates passing. The JSON keeps per-request latencies, gate decisions, candidate stop times, and trace trend aggregates. The Compose overlay is declarative deployment configuration. The run does not demonstrate Kubernetes, Terraform, GitOps, production alert delivery, server-side OpenTelemetry spans, or a traffic switch to the candidate. For a small restore drill, see [the isolated PostgreSQL evidence](../../artifacts/restore-drill.json). Stable services remain private.

The billing candidate uses a dedicated database role that can execute the preview hash function and cannot execute the claim function. The [ARM role check](../../artifacts/canary-role-check.txt) confirms both assertions. The operator's authenticated end-to-end billing smoke still passed after the function grants were tightened.
