CREATE TABLE IF NOT EXISTS revenue_ops.ops_agent_step (
  workflow_id uuid NOT NULL REFERENCES revenue_ops.ops_workflow(id) ON DELETE CASCADE,
  tenant text NOT NULL,
  role text NOT NULL CHECK (role IN ('planner','risk_analyst','review_writer')),
  output jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(workflow_id,role)
);
REVOKE ALL ON revenue_ops.ops_agent_step FROM PUBLIC;
GRANT SELECT,INSERT ON revenue_ops.ops_agent_step TO revenue;
