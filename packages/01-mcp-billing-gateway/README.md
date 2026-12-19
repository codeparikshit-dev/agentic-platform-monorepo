# Enterprise MCP Action Gateway | billing storage contract

The original walkthrough and its [benchmark snapshot](artifacts/recorded-walkthrough-bench.json) are preserved below. The monorepo adds a local tools/call adapter and exercises a separate HTTP workflow. See the [current integration scope](../../README.md).
 
## Verification & Scope

- **Verified (SQL Gateway + Loopback HTTP Harness):**
  - 32-session contention on one approval: 1 POST, 24 WAIT, 7 tampered-amount rejects (`2500` -> `2501` cents), 0 deadlocks.
  - Post-commit socket reset + 30s lease expiry: stale worker rejected, recovery worker reconciled `cr_501` via 1 GET -> 1 approval, 1 provider credit, 1 ledger row.
  - Benchmark (100 serial workflows, 20 forced resets): 0 duplicates, p50 `9.6 ms`, p95 `1,057.2 ms` (includes 1s retry backoff), LLM cost `$0` (infra cost unpriced).
- **Outside This Test Run (Python MCP Package):**
  - Loopback/in-memory sandbox (`504` JSON mode), `/mcp` transport integration, and OAuth 2.1 / per-tenant auth enforcement.

| Failure mode | Observed behavior | Evidence |
| --- | --- | --- |
| Tampered payload | All seven altered amounts failed the digest check. | [Terminal trace](artifacts/walkthrough.mp4) |
| Concurrent retry | One worker claimed execution. The other 24 valid callers received WAIT. | [Recorded contention results](artifacts/recorded-walkthrough-bench.json) |
| Socket reset after commit | A lookup recovered the provider receipt without a second POST. | [Terminal trace](artifacts/walkthrough.mp4) |
| Expired lease | A new worker claimed recovery. The database rejected the original worker's late completion. | [Asserted events](artifacts/trace.json) |

## What happens when the provider posts a credit and the response disappears?

The first worker commits its claim before making the HTTP call. If it loses the response, the database records uncertainty. Once the retry delay expires, another worker gets a LOOKUP instruction with the original provider key. A confirmed provider receipt and the COMMITTED transition share one database transaction. Subsequent calls return the recorded credit ID.

```mermaid
sequenceDiagram
    participant W as Worker 1
    participant DB as PostgreSQL
    participant P as HTTP sandbox
    participant R as Recovery worker
    W->>DB: Claim and commit attempt 1
    W->>P: POST credit with approved key
    P->>P: Commit cr_501
    P--xW: Reset socket
    Note over W,R: Worker 1 disappears; 30-second lease expires
    R->>DB: Claim attempt 2
    W->>DB: Late finish rejected by attempt fence
    R->>P: GET credit by original key
    P-->>R: cr_501 with approved payload
    R->>DB: Record receipt and commit
```

[Watch the 90-second terminal trace](artifacts/walkthrough.mp4) | [Download the original asciicast](artifacts/walkthrough.cast)

## Run the contention and HTTP tests

From this directory, with Node 22 and npm installed, run `npm ci` once and then `npm run bench`. The harness creates a disposable native PostgreSQL cluster and a loopback HTTP sandbox. A successful run writes [benchmark results](artifacts/bench-summary.json) and [asserted events](artifacts/trace.json). Use `node record.mjs` to capture another terminal session.

The contention test queues 32 distinct PostgreSQL sessions behind a held row lock. The harness samples each backend's lock age from pg_locks just before release, so the reported lock waits are lower bounds under deliberate contention. Seven workers submit a digest for 2501 cents. Of the 25 valid workers, one earns the POST and the rest receive WAIT. The provider resets the socket after its transaction commits. The test withholds the original completion, waits for actual lease expiry, and attempts a late completion with the old fencing token after a fresh worker claims the action.

The separate latency run executes 100 serial workflows, with a reset every fifth workflow. Timing starts before digest calculation and approval and ends after receipt persistence (including replay verification on faulted trials). Recovery timing includes the one-second uncertainty backoff. Percentiles use nearest rank. No LLM is invoked. Set INFRA_USD_PER_HOUR to your allocated infrastructure rate to estimate cost per workflow from measured wall time. A null value means the rate is unknown.

### Recorded local run

| Milliseconds | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Approval through completed workflow | 9.6 | 1057.2 | 1067.3 |
| Recovery including backoff | 1036.3 | 1052.6 | 1079.8 |
| Lock age sampled during 32-session storm | 300.6 | 365.5 | 382.7 |

The 100-workflow sample included 20 forced resets and produced 100 provider credits and 100 ledger entries. The separate storm produced one more of each. LLM cost was $0 per workflow. Infrastructure cost requires an hourly rate.

## Replay the SQL-only failure

Use a fresh disposable PostgreSQL database with psql autocommit enabled.

    psql -v ON_ERROR_STOP=1 -d gateway_test -f schema.sql
    psql -v ON_ERROR_STOP=1 -d gateway_test -f replay.sql

The fixture models the provider with a table and discards its first result. It asserts rejection of a changed amount and checks the receipt, approval count, provider count and ledger count. Expected audit events in order are APPROVAL_GRANTED, POST, UNCERTAIN, LOOKUP and POSTED.

## Service contract

* The trusted API derives the tenant and actor from verified credentials. It checks invoice ownership, currency, remaining credit capacity and billing policy before asking a human to approve. Concurrent independent approvals for one invoice require a separate balance reservation or provider-enforced cap.
* Compute the preview digest using billing.payload_hash and present its hex encoding alongside the exact fields to the reviewer. The approval endpoint verifies the decision belongs to that tenant, payload and actor, then calls approve with the reviewed digest decoded to bytea. Use the same approval UUID on retries. The digest binds payload fields. Authentication of the human decision belongs to the approval service.
* Execute claim in its own transaction. Commit before calling the provider. POST uses exactly the stored payload and key. WAIT supplies the earliest retry time. LOOKUP queries the provider by tenant and original key. Verify the returned account, key, amount, currency and invoice before calling finish with POSTED. For an authoritative absence, a worker may POST again only under the provider's atomic same-key deduplication contract and within its retention period. Otherwise retain uncertainty.
* A timeout, malformed receipt or ambiguous rejection yields UNCERTAIN. Only a provider-confirmed permanent no-credit outcome may yield DEFINITIVE_REJECTION. If the worker dies, the 30-second lease expires. A later claim increments the attempt number so stale completions fail. Lookups and repeats must stay within the provider key retention window, including after downtime.
* A recovery worker polls due IN_FLIGHT approvals and invokes claim. The fifth unsuccessful attempt becomes eligible for manual review at the next due claim. Monitor dead_letters. Resolve manually against provider records under a privileged, audited incident procedure.
* Install as a dedicated migration owner. Use separate service roles with USAGE on schema billing. Grant EXECUTE on payload_hash and approve to the trusted approval service, and on claim and finish to the execution worker. Grant the recovery worker SELECT only on tenant_id, approval_id, idem_key, payload_sha256, state and ready_at of approvals. Keep table write privileges and schema CREATE privileges with the owner. The tenant argument is trusted service input. End users must never receive these database credentials.
## Known limitations / next verification

The live test uses PostgreSQL sessions and a loopback provider with its own transaction in the same cluster. The gateway caller runs inside the harness. Public MCP transport, provider outages across separate hosts, background reaper scheduling, balance policy, and tenant authentication still need integration tests. The SQL-only replay is also usable with PGlite.

### Phase 2 / Production Hardening

Connect the Python tool handlers to the verified SQL transitions and rerun the failure scenarios through HTTP /mcp against the socket-reset provider. Record separate end-to-end results for that path.

Treat the protected gateway as an OAuth 2.1 resource server. The client requests tokens for the gateway URI using the RFC 8707 resource parameter. Validate each access token against the trusted issuer and gateway audience, reject expired or invalid tokens, and use separate credentials for downstream billing calls to prevent token passthrough. Enforce per-tool scopes and tenant membership before accessing an approval. [MCP authorization specification, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

For stateless MCP deployment, the gateway must authenticate each request, derive tenant and issuer/subject from verified credentials, and authorize the principal against the stored approval and preview digest. A delegated executor needs an explicit grant. Ignore client identity headers and return Cache-Control: private, no-store on tenant responses. These are deployment requirements.

The accompanying Python ZIP uses a different schema and service implementation. Its sandbox keeps credits in process memory and returns an HTTP 504 after commit. The native PostgreSQL measurements in this directory apply to schema.sql and bench.mjs only.




