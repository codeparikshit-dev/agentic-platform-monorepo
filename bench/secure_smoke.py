"""Authenticated smoke test for the local Compose deployment."""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request
from uuid import uuid4

values=dict(line.split("=",1) for line in Path(".env").read_text().splitlines()
            if line and not line.startswith("#") and "=" in line)
secret=values["GATEWAY_JWT_SECRET"]
tenant=str(uuid4())
device=str(uuid4())
def token(sub,tenant_id,roles):
    def enc(obj):
        return base64.urlsafe_b64encode(json.dumps(obj,separators=(",",":")).encode()).rstrip(b"=").decode()
    data=enc({"alg":"HS256","typ":"JWT"})+"."+enc({"sub":sub,"tenant_id":tenant_id,"roles":roles,
        "iss":"agentic-platform-local","aud":"mcp-billing-gateway","exp":int(time.time())+300})
    return data+"."+base64.urlsafe_b64encode(hmac.new(secret.encode(),data.encode(),hashlib.sha256).digest()).rstrip(b"=").decode()
def post(port,path,body,bearer=None):
    headers={"Content-Type":"application/json"}
    if bearer: headers["Authorization"]="Bearer "+bearer
    req=urllib.request.Request(f"http://127.0.0.1:{port}{path}",json.dumps(body).encode(),headers)
    with urllib.request.urlopen(req,timeout=15) as res: return json.load(res)
def denied(code,fn):
    try: fn()
    except urllib.error.HTTPError as exc:
        assert exc.code==code,(exc.code,code)
    else: raise AssertionError("Expected denial")
service=token("operator",tenant,["revenue:operate","billing:read","billing:issue","inference:use"])
human=token("reviewer",tenant,["billing:approve"])
job=post(8002,"/start",dict(tenant=tenant,invoice="smoke",cents=2500,reason="SLA"),service)
preview=post(8002,"/tick",job,service)
assert preview["state"]=="awaiting_review"
draft=post(8002,"/draft",job,service)
assert draft["approval_required"] and draft["path"] in ("standard","manual_review")
assert isinstance(draft["draft"],str) and draft["draft"].strip()
checkpoint=post(8002,"/status",job,service)
assert checkpoint["state"]=="awaiting_review" and checkpoint["draft_path"]==draft["path"]
print("PASS local model drafted reviewer note")
denied(403,lambda:post(8002,"/review",{**job,"digest":preview["digest"],"accept":True},service))
other=token("other",str(uuid4()),["revenue:operate"])
denied(403,lambda:post(8002,"/status",job,other))
post(8002,"/review",{**job,"digest":preview["digest"],"accept":True},human)
receipt=post(8002,"/tick",job,service)
assert receipt["state"]=="done"
assert post(8002,"/tick",job,service)["credit_id"]==receipt["credit_id"]
denied(401,lambda:post(8003,"/v1/chat/completions",{"messages":[{"role":"user","content":"test"}]}))
triage=token("triage",tenant,["triage:read"])
cross_tenant=post(8004,"/triage",{"contact":"demo-contact","transcript":"refund"},triage)
assert cross_tenant=={"crm_id":None,"route":"human_review"}
demo=token("triage-demo","demo",["triage:read"])
assert post(8004,"/triage",{"contact":"demo-contact","transcript":"refund"},demo)["crm_id"]=="crm-demo"
print("PASS triage CRM tenant isolation")
spatial=token("device",device,["spatial:read","spatial:write"])
event={"event_id":str(uuid4()),"text":"smoke","position":[0,1,2]}
assert post(8006,"/devices/"+device+"/events",event,spatial)==post(8006,"/devices/"+device+"/events",event,spatial)
denied(403,lambda:post(8006,"/devices/"+str(uuid4())+"/events",event,spatial))
print("PASS authenticated billing/revenue, tenant denial, inference denial, triage and spatial replay")
