#!/bin/sh
set -eu
for role in billing billing_canary sandbox revenue triage spatial firewall replay identity evaluation; do
  upper=$(printf '%s' "$role" | tr '[:lower:]' '[:upper:]')
  secret=$(printenv "${upper}_PASSWORD")
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v role="$role" -v pw="$secret" <<'SQL'
CREATE ROLE :"role" LOGIN PASSWORD :'pw';
SQL
done
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
GRANT USAGE ON SCHEMA billing TO billing;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA billing TO billing;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA billing FROM PUBLIC;
GRANT USAGE ON SCHEMA billing TO billing_canary;
GRANT EXECUTE ON FUNCTION billing.payload_hash(uuid,text,text,bigint,text) TO billing_canary;
GRANT SELECT (tenant_id,approval_id,payload_sha256,amount_cents) ON billing.approvals TO billing;
GRANT USAGE ON SCHEMA billing_gateway TO sandbox;
GRANT SELECT,INSERT ON billing_gateway.sandbox TO sandbox;
GRANT USAGE ON SCHEMA revenue_ops TO revenue;
GRANT SELECT,UPDATE,INSERT ON revenue_ops.ops_workflow TO revenue;
GRANT USAGE ON SCHEMA triage_copilot TO triage;
GRANT SELECT ON triage_copilot.contacts TO triage;
GRANT USAGE ON SCHEMA spatial_brain TO spatial;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA spatial_brain TO spatial;
GRANT SELECT,INSERT ON spatial_brain.events TO spatial;
GRANT USAGE ON SCHEMA tool_firewall TO firewall;
GRANT SELECT,INSERT ON ALL TABLES IN SCHEMA tool_firewall TO firewall;
GRANT USAGE ON SCHEMA workflow_replay TO replay;
GRANT SELECT,INSERT ON ALL TABLES IN SCHEMA workflow_replay TO replay;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA workflow_replay TO replay;
GRANT USAGE ON SCHEMA identity_plane TO identity;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA identity_plane TO identity;
GRANT USAGE ON SCHEMA feedback_eval TO evaluation;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA feedback_eval TO evaluation;
SQL
