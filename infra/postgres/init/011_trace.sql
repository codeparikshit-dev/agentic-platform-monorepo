CREATE TABLE IF NOT EXISTS feedback_eval.traces (
  tenant_id uuid NOT NULL,
  trace_id uuid NOT NULL,
  service text NOT NULL,
  revision text NOT NULL,
  route text NOT NULL,
  status_code integer NOT NULL,
  duration_ms numeric(12,3) NOT NULL,
  input_hash text NOT NULL,
  observed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id,trace_id),
  CONSTRAINT trace_status_range CHECK (status_code BETWEEN 100 AND 599),
  CONSTRAINT trace_duration_range CHECK (duration_ms BETWEEN 0 AND 300000)
);
CREATE INDEX IF NOT EXISTS trace_tenant_time ON feedback_eval.traces(tenant_id,observed_at DESC);
CREATE INDEX IF NOT EXISTS trace_tenant_revision ON feedback_eval.traces(tenant_id,revision,observed_at DESC);
ALTER TABLE feedback_eval.cases ADD COLUMN IF NOT EXISTS trace_id uuid;
CREATE INDEX IF NOT EXISTS case_trace_lookup ON feedback_eval.cases(tenant_id,trace_id) WHERE trace_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS feedback_eval.trace_deletions (
  deletion_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  trace_id uuid,
  deleted_count integer NOT NULL,
  actor text NOT NULL,
  occurred_at timestamptz NOT NULL DEFAULT now()
);
GRANT SELECT,INSERT,DELETE ON feedback_eval.traces TO evaluation;
GRANT SELECT,INSERT ON feedback_eval.trace_deletions TO evaluation;
GRANT SELECT,INSERT,UPDATE ON feedback_eval.cases TO evaluation;
