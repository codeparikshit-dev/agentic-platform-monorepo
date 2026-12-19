CREATE SCHEMA workflow_replay;
CREATE TABLE workflow_replay.runs(
  id uuid PRIMARY KEY, root_id uuid NOT NULL, parent_id uuid, fork_after smallint,
  tenant_id text NOT NULL, invoice text NOT NULL, cents integer NOT NULL CHECK(cents>0),
  reason text NOT NULL, policy_version text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE workflow_replay.events(
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id uuid NOT NULL REFERENCES workflow_replay.runs(id),
  step smallint NOT NULL CHECK(step BETWEEN 1 AND 6), kind text NOT NULL CHECK(kind IN('completed','failed','reused')),
  payload jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE workflow_replay.effects(
  root_id uuid NOT NULL, step smallint NOT NULL CHECK(step BETWEEN 1 AND 3),
  effect_key text NOT NULL, receipt jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(root_id,step), UNIQUE(effect_key));
CREATE FUNCTION workflow_replay.reject_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'append-only replay ledger'; END $$;
CREATE TRIGGER events_append_only BEFORE UPDATE OR DELETE ON workflow_replay.events
  FOR EACH ROW EXECUTE FUNCTION workflow_replay.reject_mutation();
CREATE TRIGGER effects_append_only BEFORE UPDATE OR DELETE ON workflow_replay.effects
  FOR EACH ROW EXECUTE FUNCTION workflow_replay.reject_mutation();
REVOKE ALL ON SCHEMA workflow_replay FROM PUBLIC;
