"""Oracle/local Compose smoke for the identity and review APIs; never writes tokens to artifacts."""
import hashlib
import json
import os
from pathlib import Path
import time
from uuid import uuid4

import httpx
import jwt

root = Path(__file__).resolve().parents[1]
values = dict(line.split("=",1) for line in (root/".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
identity = os.getenv("IDENTITY_BASE", "http://127.0.0.1:8014")
billing = os.getenv("BILLING_IDENTITY_BASE", "http://127.0.0.1:8015")
evaluation = os.getenv("EVALUATION_BASE", "http://127.0.0.1:8013")
tenant, other = str(uuid4()), str(uuid4())
admin = {"X-Admin-Secret":values["IDENTITY_ADMIN_SECRET"]}
out = {"environment":"Compose loopback APIs","synthetic_reviewers":True}

def hs(sub, roles, tid=tenant):
    return jwt.encode({"sub":sub,"tenant_id":tid,"roles":roles,"iss":"agentic-platform-local",
                       "aud":"mcp-billing-gateway","exp":int(time.time())+300},values["GATEWAY_JWT_SECRET"],algorithm="HS256")

def tool(client, token, name, args):
    return client.post(billing+"/mcp",headers={"Authorization":"Bearer "+token},json={"jsonrpc":"2.0","id":1,
        "method":"tools/call","params":{"name":name,"arguments":args}})

with httpx.Client(timeout=20) as c:
    for base in (identity,billing,evaluation):
        assert c.get(base+"/health").status_code == 200
    issued = c.post(identity+"/issue",headers=admin,json={"sub":"human-reviewer","tenant_id":tenant,
        "roles":["billing:read","billing:approve"]}).json()
    token = issued["access_token"]
    args={"tenant_id":tenant,"invoice_id":"identity-"+uuid4().hex[:12],"amount_cents":2500,"reason":"identity lab"}
    good=tool(c,token,"billing.preview_credit",args)
    assert good.status_code==200 and "result" in good.json(),good.text
    assert tool(c,token,"billing.preview_credit",{**args,"tenant_id":other}).status_code==403
    preview=good.json()["result"]["content"][0]["json"]["preview_hash"]
    approval=str(uuid4())
    approved=tool(c,token,"billing.approve_credit",{**args,"approval_id":approval,"preview_hash":preview,
        "approved_by":"spoofed"})
    assert approved.status_code==200 and "result" in approved.json(),approved.text
    key=approved.json()["result"]["content"][0]["json"]["idempotency_key"]
    service=c.post(identity+"/issue",headers=admin,json={"sub":"revenue-service","tenant_id":tenant,
        "roles":["billing:read","billing:issue"]}).json()["access_token"]
    assert tool(c,service,"billing.approve_credit",{**args,"approval_id":str(uuid4()),"preview_hash":preview}).status_code==403
    credit=tool(c,service,"billing.issue_credit",{"tenant_id":tenant,"approval_id":approval,
        "idempotency_key":key,"amount_cents":2500})
    assert credit.status_code==200 and "result" in credit.json(),credit.text
    receipt=credit.json()["result"]["content"][0]["json"]["credit_id"]
    replay=tool(c,service,"billing.issue_credit",{"tenant_id":tenant,"approval_id":approval,
        "idempotency_key":key,"amount_cents":2500})
    assert replay.json()["result"]["content"][0]["json"]["credit_id"]==receipt
    old_kid=jwt.get_unverified_header(token)["kid"]
    rotated=c.post(identity+"/rotate",headers=admin).json()["kid"]
    assert rotated!=old_kid
    assert "result" in tool(c,token,"billing.preview_credit",args).json()
    assert c.post(identity+"/revoke",headers=admin,json={"jti":issued["jti"]}).status_code==200
    assert tool(c,token,"billing.preview_credit",args).status_code==401
    expired=c.post(identity+"/issue",headers=admin,json={"sub":"expired","tenant_id":tenant,
        "roles":["billing:read"],"ttl_seconds":1}).json()["access_token"]
    time.sleep(2)
    assert tool(c,expired,"billing.preview_credit",args).status_code==401
    out["identity"]={"signed_credit_and_replay":True,"cross_tenant_denied":True,
        "service_approval_denied":True,"old_key_overlap_verified":True,"revoked_denied":True,
        "expired_denied":True,"credit_id":receipt}

    writer={"Authorization":"Bearer "+hs("case-importer",["eval:write"])}
    reviewers=[{"Authorization":"Bearer "+hs(name,["eval:review"])} for name in ("fixture-reviewer-a","fixture-reviewer-b")]
    gate_header={"Authorization":"Bearer "+hs("gate-operator",["eval:gate"])}
    first_case=None
    for version in ("baseline-v1","candidate-v2"):
        for i in range(10):
            cid=str(uuid4())
            if first_case is None:first_case=cid
            digest=hashlib.sha256(f"synthetic-case-{i}".encode()).hexdigest()
            payload={"case_id":cid,"prompt_version":"p1","model_version":version,
                     "input_hash":digest,"expected_label":"correct"}
            r=c.post(evaluation+"/cases",headers=writer,json=payload)
            assert r.status_code==200,r.text
            for reviewer in reviewers:
                label="incorrect" if version=="candidate-v2" and i==9 else "correct"
                r=c.post(evaluation+"/labels",headers=reviewer,json={"case_id":cid,"label":label})
                assert r.status_code==200,r.text
    duplicate=c.post(evaluation+"/labels",headers=reviewers[0],json={"case_id":first_case,"label":"correct"})
    assert duplicate.status_code==409
    wrong={"Authorization":"Bearer "+hs("other-reviewer",["eval:review"],other)}
    assert c.post(evaluation+"/labels",headers=wrong,json={"case_id":first_case,"label":"correct"}).status_code==404
    gate=c.post(evaluation+"/gate",headers=gate_header,json={"candidate":"candidate-v2","baseline":"baseline-v1"})
    assert gate.status_code==200 and gate.json()["decision"]=="block",gate.text
    out["evaluation"]={"case_count":20,"synthetic_label_count":40,"candidate_accuracy":gate.json()["candidate"]["accuracy"],
        "baseline_accuracy":gate.json()["baseline"]["accuracy"],"decision":"block",
        "duplicate_review_denied":True,"cross_tenant_review_denied":True}

path=root/"artifacts"/"depth-smoke.json"
path.write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out))
