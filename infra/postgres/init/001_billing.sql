BEGIN;
CREATE SCHEMA billing;
REVOKE ALL ON SCHEMA billing FROM PUBLIC;
SET LOCAL search_path = billing, pg_catalog;

-- Canonical format v1: a JSON array of typed scalar fields, encoded as UTF-8.
CREATE FUNCTION payload_hash(t uuid, invoice text, currency text, cents bigint, reason text)
RETURNS bytea LANGUAGE sql STABLE STRICT SET search_path = pg_catalog AS $$
  SELECT sha256(convert_to(json_build_array('credit.v1',t,invoice,currency,cents,reason)::text,'UTF8'))
$$;

CREATE TABLE approvals (
  tenant_id uuid NOT NULL,
  approval_id uuid NOT NULL,
  invoice_id text NOT NULL CHECK (length(invoice_id) BETWEEN 1 AND 200),
  currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
  amount_cents bigint NOT NULL CHECK (amount_cents > 0),
  reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 500),
  payload_sha256 bytea NOT NULL CHECK (length(payload_sha256)=32),
  actor text NOT NULL CHECK (length(actor)>0),
  idem_key text NOT NULL,
  state text NOT NULL DEFAULT 'PENDING' CHECK (state IN ('PENDING','IN_FLIGHT','COMMITTED','FAILED_TERMINAL')),
  attempt integer NOT NULL DEFAULT 0 CHECK (attempt BETWEEN 0 AND 5),
  ready_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id,approval_id),
  UNIQUE (tenant_id,idem_key),
  UNIQUE (tenant_id,approval_id,idem_key)
);
CREATE INDEX recovery_due ON approvals (ready_at) WHERE state='IN_FLIGHT';
CREATE TABLE ledger (
  tenant_id uuid NOT NULL, approval_id uuid NOT NULL, idem_key text NOT NULL,
  credit_id text NOT NULL CHECK (length(credit_id)>0), recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (tenant_id,approval_id), UNIQUE (tenant_id,idem_key), UNIQUE (tenant_id,credit_id),
  FOREIGN KEY (tenant_id,approval_id,idem_key) REFERENCES approvals (tenant_id,approval_id,idem_key)
);
CREATE TABLE audit (
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, ts timestamptz NOT NULL DEFAULT clock_timestamp(),
  tenant_id uuid NOT NULL, approval_id uuid NOT NULL, event text NOT NULL, attempt integer NOT NULL,
  FOREIGN KEY (tenant_id,approval_id) REFERENCES approvals
);
-- Unresolved outcomes stay IN_FLIGHT. A queue consumer alerts an operator.
CREATE TABLE dead_letters (
  tenant_id uuid NOT NULL, approval_id uuid NOT NULL, queued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (tenant_id,approval_id), FOREIGN KEY (tenant_id,approval_id) REFERENCES approvals
);

CREATE FUNCTION approve(t uuid,a uuid,i text,c text,n bigint,r text,h bytea,who text)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=billing,pg_catalog,pg_temp AS $$
DECLARE k text := 'idem:' || t || ':credit:' || a;
BEGIN
  IF h IS NULL OR h IS DISTINCT FROM payload_hash(t,i,c,n,r) THEN RAISE EXCEPTION 'preview mismatch' USING ERRCODE='22023'; END IF;
  INSERT INTO approvals(tenant_id,approval_id,invoice_id,currency,amount_cents,reason,payload_sha256,actor,idem_key)
    VALUES(t,a,i,c,n,r,h,who,k) ON CONFLICT (tenant_id,approval_id) DO NOTHING;
  IF FOUND THEN INSERT INTO audit(tenant_id,approval_id,event,attempt) VALUES(t,a,'APPROVAL_GRANTED',0);
  ELSIF NOT EXISTS(SELECT FROM approvals WHERE tenant_id=t AND approval_id=a AND payload_sha256=h AND actor=who)
    THEN RAISE EXCEPTION 'approval conflict' USING ERRCODE='22023'; END IF;
  RETURN k;
END $$;

CREATE FUNCTION claim(t uuid,a uuid,k text,h bytea)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=billing,pg_catalog,pg_temp AS $$
DECLARE p approvals; action text;
BEGIN
  SELECT * INTO STRICT p FROM approvals WHERE tenant_id=t AND approval_id=a FOR UPDATE;
  IF k IS DISTINCT FROM p.idem_key OR h IS DISTINCT FROM p.payload_sha256 THEN
    RAISE EXCEPTION 'action mismatch' USING ERRCODE='22023'; END IF;
  IF p.state='COMMITTED' THEN
    RETURN (SELECT jsonb_build_object('action','REPLAY','credit_id',credit_id) FROM ledger WHERE tenant_id=t AND approval_id=a);
  ELSIF p.state='FAILED_TERMINAL' THEN RETURN '{"action":"STOP"}';
  ELSIF p.ready_at>clock_timestamp() THEN RETURN jsonb_build_object('action','WAIT','until',p.ready_at);
  ELSIF p.attempt=5 THEN
    INSERT INTO dead_letters VALUES(t,a,clock_timestamp()) ON CONFLICT DO NOTHING;
    IF FOUND THEN INSERT INTO audit(tenant_id,approval_id,event,attempt) VALUES(t,a,'REVIEW_REQUIRED',5); END IF;
    RETURN '{"action":"REVIEW"}';
  END IF;
  action := CASE WHEN p.state='PENDING' THEN 'POST' ELSE 'LOOKUP' END;
  UPDATE approvals SET state='IN_FLIGHT',attempt=attempt+1,ready_at=clock_timestamp()+interval '30 seconds'
    WHERE tenant_id=t AND approval_id=a;
  INSERT INTO audit(tenant_id,approval_id,event,attempt) VALUES(t,a,action,p.attempt+1);
  RETURN jsonb_build_object('action',action,'attempt',p.attempt+1,'key',k,'invoice',p.invoice_id,
    'currency',p.currency,'amount_cents',p.amount_cents,'reason',p.reason);
END $$;

CREATE FUNCTION finish(t uuid,a uuid,fence integer,outcome text,provider_id text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=billing,pg_catalog,pg_temp AS $$
DECLARE p approvals;
BEGIN
  SELECT * INTO STRICT p FROM approvals WHERE tenant_id=t AND approval_id=a FOR UPDATE;
  IF p.state<>'IN_FLIGHT' OR fence IS DISTINCT FROM p.attempt OR EXISTS
    (SELECT FROM dead_letters WHERE tenant_id=t AND approval_id=a) THEN RAISE EXCEPTION 'stale attempt'; END IF;
  IF outcome='POSTED' THEN
    INSERT INTO ledger(tenant_id,approval_id,idem_key,credit_id) VALUES(t,a,p.idem_key,provider_id);
    UPDATE approvals SET state='COMMITTED' WHERE tenant_id=t AND approval_id=a;
  ELSIF outcome='DEFINITIVE_REJECTION' THEN
    UPDATE approvals SET state='FAILED_TERMINAL' WHERE tenant_id=t AND approval_id=a;
  ELSIF outcome='UNCERTAIN' THEN
    UPDATE approvals SET ready_at=clock_timestamp()+interval '1 second' * (2 ^ (fence-1))
      WHERE tenant_id=t AND approval_id=a;
  ELSE RAISE EXCEPTION 'unknown outcome'; END IF;
  INSERT INTO audit(tenant_id,approval_id,event,attempt) VALUES(t,a,outcome,fence);
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA billing FROM PUBLIC;
COMMIT;

CREATE SCHEMA billing_gateway;
CREATE TABLE billing_gateway.sandbox(key text PRIMARY KEY, credit_id uuid NOT NULL UNIQUE,payload jsonb NOT NULL);
