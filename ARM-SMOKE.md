# Oracle ARM smoke checklist

Run these blocks in order from the extracted monorepo root on the intended Oracle VM. Use Bash, Python 3 and Docker Compose v2. The credit test creates one synthetic sandbox credit per run. Use the local-only LiteLLM configuration for this pass.

### 1. Confirm the host and start the stack

```bash
set -euo pipefail
uname -m
test "$(uname -m)" = aarch64
docker compose version
test -f .env || python3 bootstrap.py
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

### 2. Check the database and service privileges

```bash
docker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d platform <<'SQL'
DO $$
DECLARE s text;
BEGIN
  FOREACH s IN ARRAY ARRAY['billing','billing_gateway','revenue_ops','llm_proxy','triage_copilot','qa_agent','spatial_brain'] LOOP
    IF to_regnamespace(s) IS NULL THEN RAISE EXCEPTION 'missing schema %',s; END IF;
  END LOOP;
  IF NOT has_table_privilege('revenue','revenue_ops.ops_workflow','UPDATE')
     OR has_table_privilege('revenue','billing.ledger','SELECT')
     OR has_schema_privilege('revenue','billing','USAGE') THEN
    RAISE EXCEPTION 'unexpected revenue privileges';
  END IF;
END $$;
SHOW server_version;
SQL
```

### 3. Probe LiteLLM from inside the Compose network

```bash
docker compose exec -T proxy python - <<'PY'
import time, urllib.request
url = "http://litellm:4000/health/liveliness"
for attempt in range(30):
    try:
        with urllib.request.urlopen(url, timeout=3) as reply:
            print("LiteLLM liveness", reply.status)
            break
    except OSError:
        if attempt == 29: raise
        time.sleep(2)
PY
```

This probes the proxy process. Model loading and inference require a separate completion test.

### 4. Issue and replay a synthetic credit

```bash
python3 - <<'PY'
import json, subprocess, uuid
from urllib.request import Request, urlopen
def post(port, path, body):
    req = Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                  {"Content-Type":"application/json"})
    with urlopen(req, timeout=10) as res:
        return json.load(res)
tenant = str(uuid.uuid4())
job = post(8002,"/start",dict(tenant=tenant,invoice="arm-smoke",cents=2500,reason="SLA"))
tick = lambda: post(8002,"/tick",job)
preview = tick()
assert preview["state"] == "awaiting_review"
post(8002,"/review",{**job,"digest":preview["digest"],"reviewer":"arm-smoke","accept":True})
bound = tick()
assert bound["state"] == "issue"
receipt = tick()
assert receipt["state"] == "done"
args = dict(tenant_id=tenant, approval_id=job["id"], idempotency_key=bound["idem_key"])
reply = post(8001,"/mcp",dict(jsonrpc="2.0",id=1,method="tools/call",
             params=dict(name="billing.issue_credit",arguments=args)))
assert reply["result"]["content"][0]["json"] == {"credit_id":receipt["credit_id"],"replay":True}
approval = uuid.UUID(job["id"])
query = f"""select (select count(*) from billing.approvals where approval_id='{approval}'),
                   (select count(*) from billing.ledger where approval_id='{approval}'),
                   (select count(*) from billing_gateway.sandbox s join billing.approvals a
                      on s.key=a.idem_key where a.approval_id='{approval}')"""
counts = subprocess.check_output(["docker","compose","exec","-T","postgres","psql","-XAt",
          "-v","ON_ERROR_STOP=1","-U","postgres","-d","platform","-c",query],text=True).strip()
assert counts == "1|1|1", counts
print("PASS", job["id"], receipt["credit_id"], "approval | ledger | provider =", counts)
PY
```

Record the host architecture, image IDs (`docker compose images`), database version and PASS line with the verification date. This run tests committed-receipt replay. The separate contention harness injects the post-commit socket reset.
