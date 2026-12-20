# Agentic platform monorepo

[Product Studio](https://parikshit-omni.duckdns.org/products/) adds five account-gated initial applications: Nexora commerce, Orbit workspace, BookFlow appointments, HirePilot applications and LedgerMind personal finance. See the [implemented workflows and remaining features](products/README.md), [video-inspired design](products/DESIGN.md) and [release evidence](products/artifacts/verification.json). These products are separate from the twenty platform packages below. Checkout is sandbox-only; no real payment or blanket production-readiness claim is made.

[Live portfolio](https://parikshit-omni.duckdns.org/media/portfolio/) · [Code-built 3D city](https://parikshit-omni.duckdns.org/media/portfolio/experience/) · [Advanced project index](https://parikshit-omni.duckdns.org/media/portfolio/advanced.html) · [Current service health](https://parikshit-omni.duckdns.org/media/portfolio/status.json) · [Oracle ARM smoke checklist](ARM-SMOKE.md)

The [Git-backed Oracle release path](ops/README.md) pulls approved `main` commits into a private VM checkout and checks the six core containers before refreshing the static site. The additional labs below are published as runnable code and measured artifacts; they are not all continuous production services.

## What happens when a billing action succeeds but its receipt disappears?

The gateway binds the approved payload to one provider key. The ops engine checkpoints before calling it. A worker can resume an uncertain action with that key. The billing harness injects an actual socket reset and tests lease expiry with 32 PostgreSQL sessions. A separate loopback HTTP test drives the revenue API through the billing adapter to a durable sandbox receipt.

```mermaid
flowchart LR
    T[Triage] -->|credit handoff| R[Revenue ops]
    R -->|reviewed action| B[Billing tool endpoint]
    B --> S[Billing sandbox]
    R --> PG[(PostgreSQL)]
    B --> PG
    S --> PG
    T --> PG
    M[Spatial sync] --> PG
    P[Inference policy API] --> L[LiteLLM]
    L --> O[Local Ollama]
    L -. explicit opt-in .-> C[Cloud providers]
    Q[QA service] --> X[Fixed regression suite]
    QR[Operator QA runner] --> XC[Disposable container]
```

[90-second billing trace](packages/01-mcp-billing-gateway/artifacts/walkthrough.mp4) · [Original recording's measurements](packages/01-mcp-billing-gateway/artifacts/recorded-walkthrough-bench.json) · [Latest six-suite results](artifacts/portfolio-bench.json)

## Local benchmark snapshot

| Project | Local suite | Trials | p50 | p95 | LLM cost | Boundary exercised |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [Billing Action Gateway](packages/01-mcp-billing-gateway/README.md) | Passed | 100 | 10.8 ms | 1039.2 ms | $0 | Lease fencing and provider-key replay |
| [Revenue & Ops Engine](packages/02-revenue-ops-engine/README.md) | Passed | 30 | 18.2 ms | 35.9 ms | $0 | Reviewed digest and bounded attempts |
| [LLM Eval Proxy](packages/03-llm-eval-proxy/README.md) | Passed | 12 | 27.6 ms | 32.7 ms | $0 | Local routing and redaction fixture |
| [Voice & Messaging Triage](packages/04-voice-triage-copilot/README.md) | Passed | 12 | 94.2 ms | 113.2 ms | $0 | CRM lookup and WebSocket handoff |
| [Sandboxed QA Agent](packages/05-sandbox-qa-agent/README.md) | Passed | 12 | 359.7 ms | 393.9 ms | $0 | Fixed suite and denied diff |
| [Spatial Cloud Brain](packages/06-spatial-cloud-brain/README.md) | Passed | 12 | 521.9 ms | 612.9 ms | $0 | Per-device deduplication and cursor sync |

All six suites made zero paid API calls. This table describes the original local suites: the proxy row uses a fixture response. The ARM results below exercise live local inference, audio, repository execution and concurrent client sync. Hosting cost is unpriced.

## Five advanced systems built on the same platform

| Project | Current proof | Boundary |
| --- | --- | --- |
| [Hybrid RAG + citation eval](packages/07-hybrid-rag/README.md) | [50-question ARM benchmark](artifacts/rag-bench.json): recall@3 18% dense-only → 100% hybrid; p95 19.15 → 20.53 ms; unknown case abstained | Synthetic case-ID corpus; exact-span answers |
| [Prompt-injection & tool firewall](packages/08-tool-firewall/README.md) | [50/50 template attacks blocked, 0/30 benign blocked](artifacts/firewall-redteam.json); [authenticated billing replay](artifacts/firewall-e2e.json) | Hand-authored rules; private API and dedicated DB role |
| [QLoRA tool-calling SLM](packages/09-qlora-tool-slm/README.md) | [T4 comparison](artifacts/qlora-t4-summary.json): 0/50 → 50/50 strict JSON and exact arguments; 24.23 → 11.49 tokens/s | Synthetic templates; summary observed in Colab, trial-level GPU JSON not archived |
| [Workflow time-travel debugger](packages/10-time-travel-replay/README.md) | [Step-4 fault and fork](artifacts/replay-bench.json): 1 call each to steps 1–3, same credit receipt; [API test](artifacts/replay-api.json) | Append-only Postgres ledger; private API |
| [Prompt/model CI gate](packages/11-prompt-model-ci/README.md) | [Local comparison](artifacts/prompt-ci-report.json), [broken-prompt report](artifacts/prompt-ci-broken.json), and [failed GitHub PR check](https://github.com/codeparikshit-dev/agentic-platform-monorepo/pull/1) | `regression` is required on `main`; 12 synthetic cases |

The optional `advanced` Compose profile starts the firewall and replay APIs on loopback ports 8008 and 8010. For an existing PostgreSQL volume, run `python bench/install_advanced.py --project <compose-project>` to install their dedicated roles and schemas. The RAG and CI benchmarks reuse private Ollama and Qdrant; they make no paid API calls. The five new projects do not change the original six-suite latency table.

## Three depth projects (isolated ARM verification)

| Project | Executable proof | Verification boundary |
| --- | --- | --- |
| [Reliability incident lab](packages/12-reliability-lab/README.md) | [ARM loopback HTTP drill](artifacts/reliability-drill.json): provider fault caused 2 failed requests; both faults alerted after the second violating probe and recovered on the next probe. [Disposable restore](artifacts/restore-drill.json): 20 rows and fingerprint matched in 1.89 s | Isolated fault server and synthetic schema; no live alert or production RTO claim |
| [Human-reviewed evaluation platform](packages/13-feedback-eval/README.md) | [ARM Compose API smoke](artifacts/depth-smoke.json): 20 cases, 40 labels, 90% candidate blocked vs. 100% baseline | Synthetic fixture identities; human review pending |
| [Agent-tool identity plane](packages/14-identity-plane/README.md) | [ARM Compose API smoke](artifacts/depth-smoke.json): signed credit and replay, tenant/scope/revocation/expiry denial, key overlap | Private Ed25519 issuer lab; not full OAuth/OIDC |

For an existing Compose volume, run `python bench/install_depth.py --project <compose-project>` and enable the `identity-lab` and `evaluation` profiles. Run `python bench/depth_smoke.py` with the root Python requirements installed; on ARM, the smoke ran in the built identity image with the checkout mounted at `/work` and host networking. The new APIs use loopback ports 8013–8015. Identity signing keys are stored in PostgreSQL and a separate admin secret stays in `.env`. The existing billing endpoint keeps its previous authentication mode; `billing-identity` is an isolated verifier replica. The API smoke ran on Oracle ARM with PostgreSQL and the sandbox; the reliability drill ran there against an ephemeral HTTP server. None of these tests used paid APIs.

```sh
docker compose -p portfolio-smoke-y2jmzv --profile identity-lab --profile evaluation up -d --build --wait identity billing-identity evaluation
docker run --rm --network host --user 0:0 -v "$PWD:/work" -w /work portfolio-smoke-y2jmzv-identity python bench/depth_smoke.py
python3 packages/12-reliability-lab/run.py
python3 packages/12-reliability-lab/restore.py --project portfolio-smoke-y2jmzv
```

The `docker run` command reads `.env` and writes a local artifact, so it uses root inside a short-lived test container. Run it only from a trusted checkout. The API services themselves run as the unprivileged image user.

## Deployment, trace data and outcome measurement

| Project | Observed proof | Boundary |
| --- | --- | --- |
| [Deployment & SRE canary](packages/15-sre-control-plane/README.md) | [ARM run](artifacts/sre-canary.json): billing 503 and slow candidates blocked; healthy billing candidate passed. Inference 503 candidate blocked; healthy local-inference candidate passed. Faulted candidates stopped; stable services remained available. [Preview-only DB role](artifacts/canary-role-check.txt) denied billing claims. | Private Compose candidates and client-observed traces; no production traffic switch, Kubernetes or Terraform claim |
| [Agent trace & evaluation data](packages/16-agent-trace-platform/README.md) | [ARM API smoke](artifacts/trace-platform-smoke.json): idempotent ingest, altered ID conflict, tenant denial, late labels, trend drill-down and deletion; SRE run ingested real preview/inference probes; [DB role blocked from billing](artifacts/trace-role-check.txt) | Synthetic tenant and labels; custom trace ingestion, not OTLP |
| [Customer automation outcomes study](packages/17-customer-outcomes/README.md) | [Synthetic report](artifacts/customer-outcomes-synthetic.json): 288 before / 279 after eligible leads, channel-standardized booking difference +3.73 percentage points with 95% bootstrap interval -1.31 to +8.80 | Fictional leads only; no client outcome or causal impact claim |

For the existing ARM PostgreSQL volume, run `python3 bench/install_trace.py --project portfolio-smoke-y2jmzv` and `python3 bench/install_canary.py --project portfolio-smoke-y2jmzv`, then rebuild the private `evaluation` service and run `bench/trace_smoke.py` with the root Python requirements. The SRE CLI uses `packages/15-sre-control-plane/canary.compose.yml` to start candidates on loopback ports 8016 and 8017, enforce latency/error gates, and stop failed candidates. It tests billing previews only, so it creates no credits. The billing canary's database role can compute a preview hash but cannot claim a credit. The trace API stores status, duration, revision and a hashed synthetic input, without raw prompts. `packages/17-customer-outcomes/measure.py` runs offline and makes no paid API calls.

## Kubernetes, GPU and million-row evaluation labs

| Project | Measured proof | Boundary |
| --- | --- | --- |
| [Kubernetes Agent Operator](packages/18-k8s-agent-operator/README.md) | [Oracle ARM kind drill](artifacts/k8s-operator-smoke.json): wrong-tenant workload removed, invalid replica count rejected, deleted Deployment restored in 1.34 s; 12 reconciles p95 1.02 s | Disposable one-namespace cluster; Compose billing stayed healthy and received zero mutations |
| [GPU Inference Capacity Lab](packages/19-gpu-inference-capacity/README.md) | [Observed free T4 summary](artifacts/gpu-capacity-summary.json): at batch 8, Transformers 77.67 output tok/s vs vLLM 53.82, with 356.76 vs 1061.03 ms p95 batch completion | Same tiny model and 32 synthetic prompts; offline batches, no HTTP or first-token measurement; trial JSON not archived |
| [Evaluation Correctness at Scale](packages/20-eval-correctness-scale/README.md) | [Oracle ARM million-row drill](artifacts/eval-scale.json): 10,000 late labels, two metric versions, zero derived/raw mismatches, tenant deletion left zero rows, one of four partitions scanned | Disposable synthetic Postgres schema; 148.67 ms p95 includes CLI round trip |

These are runnable labs, not additional live public APIs. The Kubernetes test used a private kind cluster which can be deleted after verification. The GPU notebook ran on a free Colab T4, outside the Oracle ARM VM. The evaluation scale drill runs against the existing ARM PostgreSQL container and drops its temporary schema. Paid model API spend was $0; compute and hosting costs are unpriced.

## Verified on Oracle ARM and Phase 2 scope

The test database uses the native binary pinned in the billing package. Compose targets PostgreSQL 16 with distinct service logins and per-schema grants. The loopback HTTP workflow runs with separate billing, revenue and sandbox credentials and checks that the revenue role cannot read the billing ledger. The other route fixtures use disposable database-owner credentials. The APIs bind to private interfaces. JWT scopes protect the six APIs, with CRM lookup bound to the triage token's tenant and device IDs bound to the spatial token's tenant_id. The local development profile shares its signing secret. The [production profile](ops/README.md) delegates verification to identity. The billing adapter implements the supplied tools/call contract. Full MCP negotiation and OAuth are pending.

The six-project Compose smoke test passed on Oracle ARM with PostgreSQL 16.16. The authenticated deployment also passed a synthetic credit, replay, tenant denial, service approval denial, inference denial, triage and spatial replay checks. [VM smoke results](artifacts/oracle-arm-smoke.txt) · [Replay script](bench/arm-smoke.sh)

New ARM checks: [10 exact-word prompts](artifacts/live-inference-eval.json) (7 exact matches), [10 JSON schema prompts](artifacts/json-schema-eval.json) (10 valid and 10 exact matches, 559.31 ms p95), [local fallback after an injected outage](artifacts/local-fallback.json), [authenticated advisory path and model draft into a reviewed billing workflow](bench/secure_smoke.py), [synthetic speech through local STT, CRM routing and TTS](artifacts/voice-demo.json), [public GitHub clone in a disposable QA container](artifacts/qa-public-run.json), and [two-client spatial cursor sync](artifacts/spatial-client-sync.json) (40 events). [Audio demo](artifacts/voice-demo.mp4). These are separate from the original six-suite latency table.

The [one-command ARM replay](bench/arm_live_all.py) passed all six live checks and wrote a [timestamped summary](artifacts/arm-live-summary.json). From the private VM checkout, run `../voice-env/bin/python bench/arm_live_all.py`. It needs the local Ollama model, Docker, ffmpeg and the existing private Kokoro service. The command makes no paid API calls; infrastructure cost is unpriced.

Cloud-provider failover, retrieval inside the original inference proxy, real microphone/telephony, arbitrary project dependency installation, signed PR posting and Unreal device integration remain unverified. The separate hybrid RAG project does exercise Qdrant retrieval on synthetic documents. The QA HTTP endpoint still executes its shipped fixture. Its Compose service has a read-only filesystem, dropped capabilities and an internal network. The separate operator CLI runner accepts a local checkout or public GitHub URL and executes pytest in a network-isolated container using the host Docker daemon.


## Local Compose startup

Run the following in the extracted project root on a machine with Docker Compose v2, Python 3 and sufficient disk space for the images and model. Bootstrap generates distinct credentials in a new local .env file. Initialize against a fresh Compose volume. The PostgreSQL image runs init scripts only when it creates a database cluster.

```sh
python bootstrap.py
docker compose config --quiet
docker compose up -d --wait
docker compose exec ollama ollama pull qwen2.5:0.5b
```

The services use loopback host ports 8001 through 8006 in package order. GET /health checks each API. The inference service additionally needs a pulled model for completions. To conserve local memory, start a subset, for example `docker compose up -d --wait revenue`. This also starts its billing and database dependencies. Qdrant is available inside Compose for future semantic retrieval.

The default LiteLLM config contains only Ollama. For a deliberate public-data run, select LITELLM_CONFIG=public.yaml and ENABLE_PUBLIC_INFERENCE=true in .env, supply provider credentials, and recreate the proxy services. Only explicit model=public-free requests enter the Groq, OpenRouter, Gemini, local fallback chain. Model=local uses Ollama. Confirm the providers' current quotas and account billing settings first. This configuration cannot guarantee an external account's spending limit. Keep sensitive inputs local. Redaction covers common email and phone patterns.

## Replay all six suites without Docker

Use Python 3.13+ in an activated virtual environment, Node 22+, and npm. Run as a regular user so the disposable native PostgreSQL server can initialize. The benchmark command reads no cloud API keys and launches no real model.

```sh
python -m pip install -r requirements.txt
npm ci --prefix packages/01-mcp-billing-gateway
npm ci --prefix packages/02-revenue-ops-engine
python bench/run_all.py
```

The billing benchmark waits through an actual 30-second lease. The runner then tests revenue checkpoints with PGlite, starts a separate native database, exercises three services over TCP, and evaluates routes for the remaining packages. Metrics are wall-clock times per scenario. They include different work and should be interpreted within each row. An expected rejection is a passing assertion. A null duplicate rate means that suite has no duplicate-rate measurement. No infrastructure price was supplied.

## Upstream runtimes and portfolio code

| Project | Upstream runtime | Portfolio implementation |
| --- | --- | --- |
| Billing | PostgreSQL, FastAPI | Approval-bound SQL state machine, HTTP tool adapter, sandbox and contention harness |
| Revenue ops | Node, PostgreSQL, PGlite | Durable steps, human decision, lease fencing and bounded recovery |
| Eval proxy | LiteLLM, Ollama | OpenAI-style text request validation, redaction, output cap, local-model eval and routing policy |
| Triage | FastAPI WebSockets, PostgreSQL, whisper.cpp, Kokoro | Audio and transcript routing, contact lookup and credit-review handoff |
| QA | Python, Docker | Fixed-suite API, diff screening, digest-linked evidence and operator container runner |
| Spatial | FastAPI, PostgreSQL | Per-device event ordering, same-ID conflict detection and cursor sync |

LiteLLM handles provider fallback. The public profile has not been exercised with provider credentials. The voice profile runs whisper.cpp; the ARM audio demo connects to an existing Kokoro service on the private Omni network using `compose.voice-omni.yml`. Optional profiles also expose n8n (`workflow-ui`), LiveKit Server (`voice`) and an OpenTelemetry collector (`observability`). These are integration points; no live LiveKit media session or automatic OTLP instrumentation is claimed. Upstream images retain their own licenses. In particular, n8n's community distribution uses its Sustainable Use License. [LiteLLM fallback configuration](https://docs.litellm.ai/docs/proxy/reliability) · [LiveKit Server](https://github.com/livekit/livekit) · [n8n license](https://docs.n8n.io/sustainable-use-license/)

## Live deployment

[Open the public portfolio](https://parikshit-omni.duckdns.org/media/portfolio/) for all six project pages and timestamped health reports. The public route serves static files through Caddy. The six service APIs stay on the VM's private interfaces.

The Oracle deployment uses docker-compose.yml, compose.production.yml and compose.voice-omni.yml. The last file attaches triage to the existing private Kokoro network. The public-portfolio directory holds the static site. On this VM the ubuntu crontab runs bench/portfolio-status.py once per minute from its deployed copy, writing the six Docker health states to the static site's status.json.

Existing Compose volumes need [the triage tenant migration](infra/postgres/migrations/007_triage_tenant.sql) and [the revenue draft-path migration](infra/postgres/migrations/008_revenue_draft_path.sql) before deploying these images. The triage migration assigns the bundled demo contact to tenant `demo` and stops if other contacts need manual tenant mapping. Fresh volumes use the updated init schemas directly.


## Authentication boundary

The billing tool adapter and revenue HTTP server now require HS256 bearer tokens. The billing boundary checks issuer, audience, expiry, tenant and tool scope. Approval identity comes from the signed subject. Revenue review forwards the human's token for the approval step. Other billing calls use short-lived service tokens minted with billing:read and billing:issue. Rate limits are per principal and route within each process.

These checks passed in `python bench/auth_checks.py` and an authenticated ARM cross-service workflow. The service token must match the workflow tenant and have billing:read and billing:issue. A service token cannot approve. If a worker loses its approval token before binding, a reviewer must authenticate again. Shared HS256 signing keys permit any holder to mint tokens. Use an independent issuer and asymmetric verification for production.

Bootstrap creates GATEWAY_JWT_SECRET. Use bench/mint_token.py with the exported secret to issue local test tokens for a tenant and the required scopes. In local development the revenue engine mints short-lived, scoped service tokens for billing calls. The triage, spatial, inference and QA APIs use the same verification module. Spatial device IDs must match the token tenant_id. The shared signing key grants token-minting authority to its holders. Use an independent issuer and asymmetric verification for production.


## Security verification

See the [ARM image maintenance runbook](ops/README.md#arm-candidate-checks) for the running-image scan and PostgreSQL compatibility checks. The original artifacts below predate the production image changes. On 2026-12-19 the ARM scan after PR #12 covered 17 images, including 13 recent scans matched by image ID. It found zero critical findings and zero fixable highs. There were 661 high occurrences without a published fix across images, including repeated packages.

| Control | Evidence |
| --- | --- |
| Billing JWT and reviewer binding | Passed [auth checks](bench/auth_checks.py) |
| Revenue and billing authorization | Passed [authenticated ARM smoke](bench/secure_smoke.py) |
| Triage, spatial, inference and QA scopes | Shared guard installed; triage tenant isolation, spatial and inference exercised on ARM |
| Rate limits | Passed local token-bucket test, including 429 |
| Dependency audit | pip-audit and npm audit reported no known vulnerabilities after updating PyJWT |
| Container vulnerability scan | [Trivy results](artifacts/trivy-summary.json) contain HIGH findings. Rebuilt application images have zero reported CRITICAL findings. |

The historical scan covers the seven custom application images plus whisper.cpp and the QA runner. Third-party infrastructure images require separate scanning. Remaining Debian HIGH findings in the Python service images have no fixed version in the current Trivy database. Review the summary as new fixes appear. The production override isolates the HS256 key in identity. Limits remain per process. Production multi-tenant use needs an independent issuer, key rotation, resource-level authorization and a shared rate limiter.
