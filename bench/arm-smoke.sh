set -eu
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
python3 - <<'PY'
import json,urllib.request,urllib.error,uuid
def req(port,path,data=None):
    body=None if data is None else json.dumps(data).encode()
    r=urllib.request.Request(f'http://127.0.0.1:{port}{path}',body,{'Content-Type':'application/json'})
    with urllib.request.urlopen(r,timeout=20) as res:return json.load(res)
try:
    req(8003,'/v1/chat/completions',{'model':'public-free','messages':[{'role':'user','content':'ARM smoke'}]})
except urllib.error.HTTPError as e:assert e.code==403
else:raise AssertionError('public request accepted')
print('PASS proxy blocks public inference')
assert req(8004,'/triage',{'contact':'demo-contact','transcript':'refund please'})['route']=='human_review'
print('PASS triage human handoff')
import subprocess
qa = subprocess.check_output(["docker","compose","exec","-T","qa","python","-c",
    "import urllib.request;print(urllib.request.urlopen(urllib.request.Request('http://localhost:8000/run',data=b'{}',headers={'Content-Type':'application/json'})).read().decode())"],text=True)
assert json.loads(qa)["passed"]
print('PASS QA fixed suite')
p='/devices/'+str(uuid.uuid4())+'/events'
e={'event_id':str(uuid.uuid4()),'text':'smoke','position':[0,1,2]}
assert req(8006,p,e)==req(8006,p,e)
assert len(req(8006,p)['events'])==1
print('PASS spatial replay and cursor')
PY
