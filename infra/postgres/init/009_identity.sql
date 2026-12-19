CREATE SCHEMA IF NOT EXISTS identity_plane;
CREATE TABLE IF NOT EXISTS identity_plane.signing_keys (
  kid text PRIMARY KEY,
  private_seed bytea NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  issue_enabled boolean NOT NULL DEFAULT true,
  verify_until timestamptz
);
CREATE TABLE IF NOT EXISTS identity_plane.revoked (
  jti uuid PRIMARY KEY,
  revoked_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS identity_plane.audit (
  event_id uuid PRIMARY KEY,
  event_type text NOT NULL,
  subject text,
  tenant_id uuid,
  kid text,
  created_at timestamptz NOT NULL DEFAULT now()
);
