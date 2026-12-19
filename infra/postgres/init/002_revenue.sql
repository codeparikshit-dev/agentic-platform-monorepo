CREATE SCHEMA revenue_ops;
SET search_path=revenue_ops;
CREATE TABLE IF NOT EXISTS ops_workflow (
  id uuid PRIMARY KEY,
  tenant text NOT NULL CHECK (length(tenant)>0),
  invoice text NOT NULL CHECK (length(invoice)>0),
  cents integer NOT NULL CHECK (cents>0),
  reason text NOT NULL CHECK (length(reason)>0),
  state text NOT NULL DEFAULT 'preview' CHECK (state IN
    ('preview','awaiting_review','bind','issue','done','manual_review','rejected')),
  digest text, reviewer text, idem_key text, credit_id text, draft_text text,
  draft_path text CHECK (draft_path IN ('standard','manual_review')),
  attempt integer NOT NULL DEFAULT 0 CHECK (attempt BETWEEN 0 AND 3),
  generation integer NOT NULL DEFAULT 0,
  due_at timestamptz NOT NULL DEFAULT now()
);

RESET search_path;
