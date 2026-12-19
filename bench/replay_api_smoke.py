"""Exercise the authenticated time-travel HTTP API and tenant boundary."""
import base64
import hashlib
import hmac
import json
from pathlib import Path
import time
import urllib.error
import urllib.request
from uuid import uuid4

root=Path(__file__).resolve().parents[1]
env=dict(line.split("=",1) for line in (root/".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
tenant=str(uuid4())

def token(subject, tenant_id, roles):
    def enc(value):return base64.urlsafe_b64encode(json.dumps(value,separators=(",",":")).encode()).rstrip(b"=").decode()
    unsigned=enc({"alg":"HS256","typ":"JWT"})+"."+enc({"sub":subject,"tenant_id":tenant_id,
      "roles":roles,"iss":"agentic-platform-local","aud":"mcp-billing-gateway","exp":int(time.time())+300})
    signature=hmac.new(env["GATEWAY_JWT_SECRET"].encode(),unsigned.encode(),hashlib.sha256).digest()
    return unsigned+"."+base64.urlsafe_b64encode(signature).rstrip(b"=").decode()

operator=token("replay-operator",tenant,["replay:operate","replay:read"])
human=token("replay-reviewer",tenant,["replay:operate","replay:read","billing:approve"])
other=token("other",str(uuid4()),["replay:read"])

def call(path, bearer, body=None):
    request=urllib.request.Request("http://127.0.0.1:8010"+path,
       None if body is None else json.dumps(body).encode(),
       {"Authorization":"Bearer "+bearer,"Content-Type":"application/json"},
       method="GET" if body is None else "POST")
    with urllib.request.urlopen(request,timeout=30) as response:return json.load(response)

run=call("/runs",operator,{"invoice":"api-replay","cents":2500,"reason":"SLA"})["run_id"]
for step in range(1,5):
    result=call(f"/runs/{run}/advance",human if step==2 else operator,{})
    assert result["step"]==step
assert result["state"]=="failed"
try: call(f"/runs/{run}",other)
except urllib.error.HTTPError as error: assert error.code==403
else: raise AssertionError("Cross-tenant read allowed")
branch=call(f"/runs/{run}/fork",operator,{"after_step":3,"policy_version":"revised_policy"})["run_id"]
for step in range(4,7):
    result=call(f"/runs/{branch}/advance",operator,{})
    assert result["step"]==step
assert result["state"]=="done"
history=call(f"/runs/{branch}",operator)["events"]
assert [item["kind"] for item in history[:3]]==["reused"]*3
report={"cross_tenant_denied":True,"failure_step":4,"forked_after":3,"reused_steps":[1,2,3],
        "final_state":"done","same_credit_receipt":history[2]["payload"]["credit_id"]==call(f"/runs/{run}",operator)["events"][2]["payload"]["credit_id"]}
(root/"artifacts/replay-api.json").write_text(json.dumps(report,indent=2)+"\n")
print("PASS replay API auth, fork, reused receipts and tenant denial")
