CREATE SCHEMA triage_copilot;
CREATE TABLE triage_copilot.contacts(contact text PRIMARY KEY,crm_id text NOT NULL);
INSERT INTO triage_copilot.contacts VALUES ('demo-contact','crm-demo');
