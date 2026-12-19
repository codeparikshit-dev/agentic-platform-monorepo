-- Run after schema.sql in a disposable database. Provider table represents an
-- independent durable service. Each statement below commits in autocommit mode.
CREATE TEMP TABLE run AS SELECT gen_random_uuid() AS t, gen_random_uuid() AS a;
ALTER TABLE run ADD COLUMN h bytea, ADD COLUMN k text, ADD COLUMN command jsonb;
UPDATE run SET h=billing.payload_hash(t,'inv_9042','USD',2500,'SLA_DOWNTIME');
UPDATE run SET k=billing.approve(t,a,'inv_9042','USD',2500,'SLA_DOWNTIME',h,'lead@example.test');
DO $$
DECLARE x run;
BEGIN
  SELECT * INTO x FROM run;
  BEGIN
    PERFORM billing.approve(x.t,x.a,'inv_9042','USD',2501,'SLA_DOWNTIME',x.h,'lead@example.test');
    RAISE EXCEPTION 'accepted modified payload';
  EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
END $$;
UPDATE run SET command=billing.claim(t,a,k,h);
CREATE TEMP TABLE provider (k text PRIMARY KEY, credit_id text UNIQUE);
INSERT INTO provider SELECT k,'cr_501' FROM run WHERE command->>'action'='POST';
-- Simulate losing the response after the provider committed.
SELECT billing.finish(t,a,1,'UNCERTAIN') FROM run;
SELECT pg_sleep(1.05);
UPDATE run SET command=billing.claim(t,a,k,h);
SELECT billing.finish(t,a,2,'POSTED',provider.credit_id) FROM run JOIN provider USING(k)
WHERE command->>'action'='LOOKUP';
UPDATE run SET command=billing.claim(t,a,k,h);
DO $$
BEGIN
  IF (SELECT command FROM run) IS DISTINCT FROM '{"action":"REPLAY","credit_id":"cr_501"}'::jsonb
    OR (SELECT count(*) FROM provider) <> 1
    OR (SELECT count(*) FROM billing.ledger JOIN run ON tenant_id=t AND approval_id=a) <> 1
    OR (SELECT count(*) FROM billing.audit JOIN run ON tenant_id=t AND approval_id=a WHERE event='APPROVAL_GRANTED') <> 1
    THEN RAISE EXCEPTION 'receipt or cardinality mismatch'; END IF;
END $$;
SELECT seq,event,attempt FROM billing.audit JOIN run ON tenant_id=t AND approval_id=a ORDER BY seq;
