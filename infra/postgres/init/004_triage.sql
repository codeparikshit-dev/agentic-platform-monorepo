CREATE SCHEMA triage_copilot;
CREATE TABLE triage_copilot.contacts(tenant_id text NOT NULL,contact text NOT NULL,crm_id text NOT NULL,
  PRIMARY KEY(tenant_id,contact));
INSERT INTO triage_copilot.contacts VALUES ('demo','demo-contact','crm-demo');
