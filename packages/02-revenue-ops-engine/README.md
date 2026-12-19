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

## Verified and Phase 2

The monorepo adds server.mjs and a separate [loopback HTTP test](../../bench/http_workflow.py) for the Node service, Python SQL adapter and durable sandbox. The original scaffold test and benchmark below still use PGlite.

The test uses PGlite and an in-process gateway fixture. A reconstructed worker uses the original workflow state and receives the fixture's original credit receipt. The deterministic path has a zero-token budget and makes no model calls. Infrastructure cost is unpriced.

The scaffold contains a PostgreSQL CLI and HTTP tool adapter for the supplied Python gateway contract. Live integration with that service, authenticated approval, separate planner and executor agents, nonzero token reservations for model calls, automated scheduling, and multi-session testing remain Phase 2. This scaffold is intended for trusted local development.

