CREATE SCHEMA tool_firewall;
CREATE TABLE tool_firewall.previews(
  tenant_id text NOT NULL, preview_hash text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,preview_hash));
CREATE TABLE tool_firewall.approvals(
  tenant_id text NOT NULL, approval_id uuid NOT NULL, preview_hash text NOT NULL,
  idempotency_key text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,approval_id));
REVOKE ALL ON SCHEMA tool_firewall FROM PUBLIC;
