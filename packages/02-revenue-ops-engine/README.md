# Stateful Multi-Agent Revenue & Ops Engine

## What happens if the billing gateway issues a credit and the ops worker loses the reply?

The next worker resumes at the issue checkpoint and submits the same approval ID and gateway-issued key. The gateway owns billing idempotency. Each tick reserves one attempt before contacting it. A generation counter fences superseded workers, and a 30-second lease makes abandoned work eligible again. Three unsuccessful attempts at a step route the case to manual review.

```mermaid
stateDiagram-v2
    [*] --> preview
    preview --> awaiting_review: gateway preview
    awaiting_review --> rejected: human rejects
    awaiting_review --> bind: human approves digest
    bind --> issue: gateway binds approval
    issue --> done: receipt checkpointed
    preview --> manual_review: attempts exhausted
    bind --> manual_review: attempts exhausted
    issue --> manual_review: attempts exhausted
```

## Replay

With Node 22+, run `npm ci` and `npm test`. The test checks the review gate, changed digest, lost receipt, worker reconstruction with an existing database, same-key replay, and fallback on missing tool output. It writes [local benchmark results](artifacts/bench-summary.json) for 30 serial successful workflows with immediate scripted review.

## Run one workflow

Set DATABASE_URL to a PostgreSQL database for this engine and GATEWAY_URL to the Python billing gateway's /mcp endpoint. Use a trusted local operator account. The reviewer must inspect the proposed amount, reason and digest before approving it.

    npm run ops -- init
    npm run ops -- start demo inv_9042 2500 SLA
    npm run ops -- tick <workflow-id>
    npm run ops -- status <workflow-id>
    npm run ops -- review <workflow-id> <digest> <reviewer> approve
    npm run ops -- tick <workflow-id>
    npm run ops -- tick <workflow-id>

Replace the sample tenant and invoice with a matching pair in the gateway database. Each tick performs at most one tool call. The status command shows the current state, due time and receipt. Supply reject in the review command to close the workflow without a mutation.

The HTTP service also exposes an authenticated `/draft` step. It asks the private local model for an advisory `standard` or `manual_review` path and a short reviewer note. An invalid path defaults to `manual_review`. Both fields are checkpointed, and the workflow stays in `awaiting_review` until a separate human approval. The [ARM smoke test](../../bench/secure_smoke.py) exercised drafting, checkpointing, approval, credit issuance, replay and tenant denial end to end.

## Verified and Phase 2

The monorepo adds server.mjs and a separate [loopback HTTP test](../../bench/http_workflow.py) for the Node service, Python SQL adapter and durable sandbox. The original scaffold test and benchmark below still use PGlite.

The package regression test uses PGlite and an in-process gateway fixture. A reconstructed worker uses the original workflow state and receives the fixture's original credit receipt. The deterministic path has a zero-token budget; the separate `/draft` step makes a capped local model call. Infrastructure cost is unpriced.

The PostgreSQL HTTP service is deployed on Oracle ARM and calls the authenticated Python billing gateway. The `/agents/run` endpoint adds three distinct bounded roles: planner, risk analyst and reviewer-note writer. Each receives invoice metadata only, calls the private local inference proxy with at most 64 output tokens, and persists one result per role before moving on. Invalid outputs route to manual review. A replay reads stored results without calling the model again. The endpoint cannot issue a credit; the existing human digest approval and gateway remain the sole mutation path. Install the additive table on an existing volume with `python3 bench/install_agents.py` before rolling out the new revenue image.

The [live ARM replay](../../artifacts/agents-arm-smoke.json) observed three initial model calls, zero model calls on replay, zero agent side effects, human approval and a replayed receipt. The [multi-agent regression](agents.test.mjs) exercises restart/replay, tenant denial, invalid-model fallback, human approval and a simulated post-commit socket reset that ends with one provider credit. Automated scheduling, measured model-token spend across all workflows, multi-session revenue contention, and open-ended agent planning remain Phase 2. This is a bounded multi-agent workflow.

