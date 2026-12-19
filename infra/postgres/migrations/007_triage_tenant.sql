-- Apply once to an existing demo database before deploying tenant-scoped triage.
-- Review any non-demo contacts before running this migration.
BEGIN;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM triage_copilot.contacts WHERE contact <> 'demo-contact') THEN
    RAISE EXCEPTION 'Assign tenant IDs to non-demo contacts before migration';
  END IF;
END $$;
ALTER TABLE triage_copilot.contacts ADD COLUMN IF NOT EXISTS tenant_id text;
UPDATE triage_copilot.contacts SET tenant_id='demo' WHERE tenant_id IS NULL;
ALTER TABLE triage_copilot.contacts ALTER COLUMN tenant_id SET NOT NULL;
ALTER TABLE triage_copilot.contacts DROP CONSTRAINT IF EXISTS contacts_pkey;
ALTER TABLE triage_copilot.contacts ADD PRIMARY KEY (tenant_id,contact);
COMMIT;
