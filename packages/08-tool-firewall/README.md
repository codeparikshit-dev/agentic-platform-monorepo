# Prompt-injection and tool-call firewall

## Can retrieved text redirect a billing action?

The private FastAPI firewall authenticates the caller, checks tool scopes and tenant claims, rejects injection patterns in tool arguments, and requires a preview through this firewall before approval and an approval through this firewall before issue. PostgreSQL stores those sequence receipts under a separate `firewall` role. The billing gateway still enforces its own digest, reviewer and provider idempotency rules.

Run `python redteam.py` for the deterministic local policy suite. [Red-team artifact](../../artifacts/firewall-redteam.json): 50/50 templated attack payloads blocked, 0/30 benign controls blocked, p95 policy evaluation **0.096 ms**. These 50 payloads are variants of 17 hand-authored patterns. The metric measures those rules, not general prompt-injection detection or full OWASP coverage.

The [authenticated ARM run](../../artifacts/firewall-e2e.json) blocked an out-of-sequence issue and an injected reason, redacted an email in an inspection request, and replayed one provider credit. Start the optional private Compose service with `docker compose --profile advanced up -d firewall`. `/mcp` listens on loopback port 8008. New volumes use `infra/postgres/init/007_firewall.sql` and the dedicated role created by `010_roles.sh`.

The service forwards the caller's billing token to the internal gateway because both services share this local resource audience. Production use needs separate resource audiences, token exchange, better canonicalization and a broader adversarial suite.
