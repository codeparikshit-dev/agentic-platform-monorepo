# Durable workflow replay and time-travel debugger

## What happens after a credit succeeds but a later step fails?

This event-sourced six-step workflow uses the existing billing gateway for preview, human approval and credit issuance (steps 1–3). PostgreSQL stores append-only events and root-scoped effect receipts. An injected failure occurs at step 4. A fork after step 3 copies the prior receipts as `reused` events and resumes steps 4–6 under a revised policy. Transaction-scoped advisory locks serialize concurrent advances and fork reuse.

The [ARM benchmark](../../artifacts/replay-bench.json) recorded one call for each of steps 1–3, three effect rows, an injected step-4 failure and the same credit receipt in both branches. The [authenticated API run](../../artifacts/replay-api.json) also passed cross-tenant denial. [Open the read-only timeline](../../artifacts/replay-viewer.html).

Start the optional private service with `docker compose --profile advanced up -d replay`; its API binds to loopback port 8010. The `replay` database role has SELECT/INSERT privileges, not UPDATE/DELETE, on the replay schema. The database has UPDATE/DELETE rejection triggers on the event and effect ledgers.

The demo holds a database transaction while a gateway call executes, so production scale needs a lease/outbox boundary. The provider idempotency key still covers the crash window after an external commit. The timeline contains synthetic invoice data, and the policy fork changes a local verification step; it does not rewrite a completed credit.
