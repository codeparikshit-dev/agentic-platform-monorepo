import os
import sys
import time
from pathlib import Path
from uuid import uuid4
import jwt
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"packages/01-mcp-billing-gateway"))
os.environ["GATEWAY_JWT_SECRET"]="test-only-secret-"*4
from app import app
client=TestClient(app)
tenant=str(uuid4())
def token(roles):
    return jwt.encode({"sub":"verified-lead","tenant_id":tenant,"roles":roles,
        "iss":"agentic-platform-local","aud":"mcp-billing-gateway","exp":int(time.time())+60},
        os.environ["GATEWAY_JWT_SECRET"],algorithm="HS256")
def call(name,args,roles=None):
    headers={} if roles is None else {"Authorization":"Bearer "+token(roles)}
    return client.post("/mcp",headers=headers,json={"id":1,"method":"tools/call",
        "params":{"name":name,"arguments":args}})
base={"tenant_id":tenant,"invoice_id":"inv-test","amount_cents":2500,"reason":"SLA"}
assert call("billing.preview_credit",base).status_code==401
assert call("billing.preview_credit",{**base,"tenant_id":str(uuid4())},["billing:read"]).status_code==403
assert call("billing.approve_credit",base,["billing:read","billing:issue"]).status_code==403
# The approval handler must use the verified subject instead of the supplied name.
from unittest.mock import patch
with patch("app.sql",side_effect=["abcd","idem"]) as sql:
    preview=call("billing.preview_credit",base,["billing:read"])
    approved=call("billing.approve_credit",{**base,"approval_id":str(uuid4()),"preview_hash":"abcd",
        "approved_by":"spoofed"},["billing:approve"])
    assert approved.status_code==200
    assert sql.call_args.args[1][-1]=="verified-lead"
print("PASS: missing token, tenant spoof, service approval denial, verified reviewer binding")

# Use an isolated subject so earlier checks do not consume this bucket.
rate_token=jwt.encode(dict(sub="rate-test",tenant_id=tenant,roles=["billing:read"],
    iss="agentic-platform-local",aud="mcp-billing-gateway",exp=int(time.time())+60),
    os.environ["GATEWAY_JWT_SECRET"],algorithm="HS256")
from auth import authenticate, limit, Principal
from fastapi import HTTPException
principal=Principal("rate-test",tenant,frozenset(["billing:read"]))
for _ in range(60): limit(principal,"test-rate")
try:
    limit(principal,"test-rate")
except HTTPException as exc:
    assert exc.status_code==429
else:
    raise AssertionError("Rate limit did not trigger")
print("PASS: rate limit")
