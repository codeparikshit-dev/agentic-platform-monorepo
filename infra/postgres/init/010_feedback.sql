CREATE SCHEMA IF NOT EXISTS feedback_eval;
CREATE TABLE IF NOT EXISTS feedback_eval.cases (
  tenant_id uuid NOT NULL,
  case_id uuid NOT NULL,
  prompt_version text NOT NULL,
  model_version text NOT NULL,
  input_hash text NOT NULL,
  expected_label text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, case_id)
);
CREATE TABLE IF NOT EXISTS feedback_eval.labels (
  tenant_id uuid NOT NULL,
  case_id uuid NOT NULL,
  reviewer text NOT NULL,
  label text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, case_id, reviewer),
  FOREIGN KEY (tenant_id, case_id) REFERENCES feedback_eval.cases(tenant_id, case_id)
);
CREATE TABLE IF NOT EXISTS feedback_eval.gates (
  tenant_id uuid NOT NULL,
  candidate text NOT NULL,
  baseline text NOT NULL,
  decision text NOT NULL,
  agreement_rate numeric NOT NULL,
  accuracy numeric NOT NULL,
  sample_count integer NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, candidate)
);
