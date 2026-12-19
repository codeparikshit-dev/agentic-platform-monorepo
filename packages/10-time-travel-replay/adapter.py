"""Use the existing billing gateway as the first three replayable tool steps."""
import base64
import hashlib
import hmac
import json
import os
import time
import urllib.request
from uuid import uuid4

def mint(tenant, subject, roles):
    def encode(value): return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=").decode()
    unsigned = encode({"alg":"HS256","typ":"JWT"}) + "." + encode({"sub":subject,"tenant_id":tenant,
        "roles":roles,"iss":"agentic-platform-local","aud":"mcp-billing-gateway","exp":int(time.time())+300})
    signature = hmac.new(os.environ["GATEWAY_JWT_SECRET"].encode(),unsigned.encode(),hashlib.sha256).digest()
    return unsigned + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()

class BillingAdapter:
    def __init__(self, authorization=None):
        self.authorization = authorization
        self.calls = {1:0,2:0,3:0}

    def delegated(self, tenant):
        if os.getenv("VERIFY_URL"):
            import httpx
            return httpx.post(os.environ["VERIFY_URL"], json={"exchange":"replay"},
                headers={"Authorization":self.authorization,"X-Delegation-Key":os.environ["DELEGATION_KEY"]}, timeout=4, trust_env=False
                ).raise_for_status().json()["access_token"]
        return mint(tenant,"replay-service",["billing:read","billing:issue"])

    def __call__(self, step, run, prior, human_token, effect_key):
        tenant = run["tenant_id"]
        common = {"tenant_id":tenant,"invoice_id":run["invoice"],"amount_cents":run["cents"],
                  "reason":run["reason"]}
        if step == 1:
            name, args = "billing.preview_credit", common
            bearer = self.delegated(tenant)
        elif step == 2:
            if not human_token: raise ValueError("Human approval token required")
            name = "billing.approve_credit"
            args = {**common,"approval_id":str(run["root_id"]),"preview_hash":prior[1]["preview_hash"]}
            bearer = human_token
        elif step == 3:
            name = "billing.issue_credit"
            args = {"tenant_id":tenant,"approval_id":str(run["root_id"]),
                    "idempotency_key":prior[2]["idempotency_key"],"amount_cents":run["cents"]}
            bearer = self.delegated(tenant)
        else: raise ValueError("No external tool at this step")
        message = {"jsonrpc":"2.0","id":str(uuid4()),"method":"tools/call",
                   "params":{"name":name,"arguments":args}}
        request = urllib.request.Request(os.environ["GATEWAY_URL"],json.dumps(message).encode(),
                  {"Authorization":"Bearer "+bearer,"Content-Type":"application/json"})
        with urllib.request.urlopen(request,timeout=15) as response: reply = json.load(response)
        if reply.get("error"): raise RuntimeError(reply["error"])
        result = reply["result"]["content"][0]["json"]
        self.calls[step] += 1
        return result
