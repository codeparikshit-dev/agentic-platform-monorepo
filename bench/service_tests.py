"""Exercise FastAPI routes through ASGI, and SQL through native PostgreSQL."""
import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
def module(prefix,file="app"):
    folder=next((root/"packages").glob(prefix+"-*"))
    if str(folder) not in sys.path: sys.path.insert(0,str(folder))
    spec=importlib.util.spec_from_file_location("service_"+prefix+"_"+file,folder/(file+".py"))
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod

def pctl(values,percent):
    import math
    return sorted(values)[math.ceil(len(values)*percent/100)-1]

def main():
    billing=module("01")
    sandbox=TestClient(module("01","sandbox").app)
    api=TestClient(billing.app)
    module_proxy=module("03")
    proxy=TestClient(module_proxy.app)
    triage=TestClient(module("04").app)
    qa=TestClient(module("05").app)
    spatial=TestClient(module("06").app)
    import jwt, secrets
    secret=secrets.token_hex(32)
    os.environ["GATEWAY_JWT_SECRET"]=secret
    def rpc(name,args):
        token=jwt.encode(dict(sub="fixture",tenant_id=args["tenant_id"],roles=["billing:read","billing:approve","billing:issue"],
            iss="agentic-platform-local",aud="mcp-billing-gateway",exp=int(time.time())+300),secret,algorithm="HS256")
        return api.post("/mcp",headers={"Authorization":"Bearer "+token},json={"id":1,"method":"tools/call","params":{"name":"billing."+name,"arguments":args}}).json()["result"]["content"][0]["json"]
    base={"tenant_id":str(uuid4()),"invoice_id":"inv-test","amount_cents":2500,"reason":"SLA"}
    digest=rpc("preview_credit",base)["preview_hash"]
    approval=str(uuid4())
    key=rpc("approve_credit",{**base,"approval_id":approval,"approved_by":"fixture","preview_hash":digest})["idempotency_key"]
    args={"tenant_id":base["tenant_id"],"approval_id":approval,"idempotency_key":key}
    os.environ["SANDBOX_URL"]="http://testserver"
    with patch.object(billing.httpx,"Client",return_value=sandbox):
        credit=rpc("issue_credit",args)
    assert rpc("issue_credit",args)=={"credit_id":credit["credit_id"],"replay":True}
    scope=["inference:use","triage:read","triage:handoff","qa:run","spatial:read","spatial:write"]
    device="demo"
    access=jwt.encode(dict(sub="fixture",tenant_id=device,roles=scope,iss="agentic-platform-local",
        aud="mcp-billing-gateway",exp=int(time.time())+300),secret,algorithm="HS256")
    for client in (proxy,triage,qa,spatial):
        client.headers["Authorization"]="Bearer "+access
    def eval_proxy():
        model=module_proxy.redact("email a@example.org or +1 555 123 4567")
        assert model=="email [EMAIL] or [PHONE]"
        r=proxy.post("/v1/chat/completions",json={"model":"public-free","messages":[{"role":"user","content":"test"}]})
        assert r.status_code==403
        def upstream(request):
            payload=json.loads(request.content)
            assert payload["messages"][0]["content"]=="hello [EMAIL]"
            assert payload["model"]=="local" and payload["max_tokens"]==16
            assert payload["response_format"]=={"type":"json_object"}
            return httpx.Response(200,json={"choices":[{"message":{"role":"assistant","content":"fixture"}}]})
        transport=httpx.MockTransport(upstream)
        client=httpx.AsyncClient(transport=transport)
        with patch.object(module_proxy.httpx,"AsyncClient",return_value=client):
            reply=proxy.post("/v1/chat/completions",json={"messages":[{"role":"user","content":"hello a@example.org"}],"max_tokens":16,"response_format":{"type":"json_object"}})
            assert reply.json()["choices"][0]["message"]["content"]=="fixture"
    os.environ["ENABLE_PUBLIC_INFERENCE"]="false"
    os.environ["LITELLM_MASTER_KEY"]="sk-test-fixture"
    os.environ["LITELLM_URL"]="http://fixture"
    def eval_triage():
        with triage.websocket_connect("/ws") as ws:
            ws.send_json({"contact":"demo-contact","transcript":"I need a refund"})
            assert ws.receive_json()=={"crm_id":"crm-demo","route":"human_review"}
    def eval_qa():
        evidence=qa.post("/run").json()
        assert evidence["passed"] and len(evidence["suite_sha256"])==64
        assert qa.post("/review",json={"diff":"+++ b/.env"}).json()["passed"] is False
    def eval_spatial():
        device=str(uuid4())
        scoped=jwt.encode(dict(sub="fixture",tenant_id=device,roles=["spatial:read","spatial:write"],
            iss="agentic-platform-local",aud="mcp-billing-gateway",exp=int(time.time())+300),secret,algorithm="HS256")
        spatial.headers["Authorization"]="Bearer "+scoped
        route=f"/devices/{device}/events"
        event={"event_id":str(uuid4()),"text":"door opened","position":[1,2,3]}
        first=spatial.post(route,json=event).json()
        assert spatial.post(route,json=event).json()==first
        assert spatial.post(route,json={**event,"text":"changed"}).status_code==409
        assert len(spatial.get(route).json()["events"])==1
        assert spatial.get(route,params={"after":first["cursor"]}).json()["events"]==[]
    result={}
    for name,fn in [("03",eval_proxy),("04",eval_triage),("05",eval_qa),("06",eval_spatial)]:
        times=[]
        for _ in range(12):
            start=time.perf_counter()
            fn()
            times.append((time.perf_counter()-start)*1000)
        result[name]={"samples":len(times),"p50_ms":pctl(times,50),"p95_ms":pctl(times,95),
                      "unexpected_error_rate":0,"duplicate_rate":0 if name=="06" else None,
                      "tokens":0,"api_usd":0}
    (root/"artifacts/service-bench.json").write_text(json.dumps(result,indent=2))
if __name__=="__main__":
    from http_workflow import test_flow
    test_flow()
    main()




