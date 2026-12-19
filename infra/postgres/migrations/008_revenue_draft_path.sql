ALTER TABLE revenue_ops.ops_workflow
  ADD COLUMN IF NOT EXISTS draft_path text CHECK (draft_path IN ('standard','manual_review'));
