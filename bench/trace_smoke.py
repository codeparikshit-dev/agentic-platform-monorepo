"""HTTP proof for idempotent traces, late labels, tenant isolation and deletion."""
import hashlib
import json
from pathlib import Path
import sys
import time
from uuid import uuid4

import httpx
import jwt

root=Path(__file__).resolve().parents[1]
values=dict(line.split("=",1) for line in (root/".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
base="http://127.0.0.1:8013"
tenant,other=str(uuid4()),str(uuid4())


def headers(sub,roles,tid=tenant):
    token=jwt.encode({"sub":sub,"tenant_id":tid,"roles":roles,"iss":"agentic-platform-local",
        "aud":"mcp-billing-gateway","exp":int(time.time())+300},values["GATEWAY_JWT_SECRET"],algorithm="HS256")
    return {"Authorization":"Bearer "+token}


trace_id=str(uuid4())
payload={"trace_id":trace_id,"service":"billing","revision":"trace-smoke-v1",
         "route":"billing.preview_credit","status_code":200,"duration_ms":12.5,
         "input_hash":hashlib.sha256(b"synthetic case").hexdigest()}
result={"environment":"Oracle ARM loopback evaluation API","synthetic":True}
with httpx.Client(timeout=10) as c:
    writer=headers("fixture-trace-writer",["eval:ingest","eval:write"])
    reader=headers("fixture-reader",["eval:read"])
    reviewer_a=headers("fixture-reviewer-a",["eval:review"])
    reviewer_b=headers("fixture-reviewer-b",["eval:review"])
    deleter=headers("fixture-deleter",["eval:delete"])
    assert c.post(base+"/traces",headers=writer,json=payload).json()["replayed"] is False
    assert c.post(base+"/traces",headers=writer,json=payload).json()["replayed"] is True
    assert c.post(base+"/traces",headers=writer,json={**payload,"status_code":503}).status_code==409
    assert c.get(base+"/traces/"+trace_id,headers=headers("other",["eval:read"],other)).status_code==404
    case_id=str(uuid4())
    case={"case_id":case_id,"prompt_version":"p-trace","model_version":"m-trace",
          "input_hash":payload["input_hash"],"expected_label":"correct","trace_id":trace_id}
    assert c.post(base+"/cases",headers=writer,json=case).status_code==200
    before=c.get(base+"/traces/"+trace_id,headers=reader).json()
    assert before["cases"][0]["label_count"]==0
    for reviewer in (reviewer_a,reviewer_b):
        assert c.post(base+"/labels",headers=reviewer,json={"case_id":case_id,"label":"correct"}).status_code==200
    after=c.get(base+"/traces/"+trace_id,headers=reader).json()
    assert after["cases"][0]["label_count"]==2 and after["cases"][0]["reviewers_agree"] is True
    trends=c.get(base+"/trends",headers=reader).json()
    assert any(x["revision"]=="trace-smoke-v1" and x["requests"]==1 for x in trends["revisions"])
    dry=c.post(base+"/retention",headers=deleter,json={"older_than_days":1,"dry_run":True}).json()
    assert dry["deleted"]==0
    assert c.delete(base+"/traces/"+trace_id,headers=headers("other",["eval:delete"],other)).status_code==404
    assert c.delete(base+"/traces/"+trace_id,headers=deleter).status_code==200
    assert c.get(base+"/traces/"+trace_id,headers=reader).status_code==404
    result.update({"idempotent_replay":True,"tampered_replay_denied":True,"cross_tenant_read_and_delete_denied":True,
                   "late_labels_attached":2,"trend_drilldown":True,"retention_dry_run":True,"delete_verified":True})

path=root/"artifacts/trace-platform-smoke.json"
path.write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result))
