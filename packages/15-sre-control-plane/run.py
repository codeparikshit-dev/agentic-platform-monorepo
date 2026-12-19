"""Private Compose canary and automatic rollback against real billing previews."""
import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

root=Path(__file__).resolve().parents[2]
overlay=root/"packages/15-sre-control-plane/canary.compose.yml"
values=dict(line.split("=",1) for line in (root/".env").read_text().splitlines() if "=" in line and not line.startswith("#"))


def token(sub,tenant,roles):
    def enc(obj):
        return base64.urlsafe_b64encode(json.dumps(obj,separators=(",",":"),sort_keys=True).encode()).rstrip(b"=").decode()
    now=int(time.time())
    payload={"sub":sub,"tenant_id":tenant,"roles":roles,"iss":"agentic-platform-local",
             "aud":"mcp-billing-gateway","iat":now,"exp":now+300}
    body=enc({"alg":"HS256","typ":"JWT"})+"."+enc(payload)
    signature=hmac.new(values["GATEWAY_JWT_SECRET"].encode(),body.encode(),hashlib.sha256).digest()
    return body+"."+base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


def request(url,access,data):
    raw=json.dumps(data).encode()
    req=Request(url,data=raw,headers={"Authorization":"Bearer "+access,"Content-Type":"application/json"})
    start=time.perf_counter()
    try:
        with urlopen(req,timeout=5) as response:
            response.read()
            status=response.status
    except HTTPError as exc:
        status=exc.code
    elapsed=round((time.perf_counter()-start)*1000,3)
    return status,elapsed


def compose(project,mode,action):
    env={**os.environ,"SRE_FAULT_MODE":mode}
    base=["docker","compose","-p",project,"-f",str(root/"docker-compose.yml"),"-f",str(overlay)]
    command=base+(["up","-d","--build","--force-recreate","--no-deps","--wait","billing-canary"] if action=="up"
                  else ["stop","billing-canary"])
    result=subprocess.run(command,cwd=root,env=env,capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError(f"Compose {action} failed: {result.stderr[-600:]}")


def probe(base,access,tenant,revision,ingest_token,number=10):
    samples=[]
    arguments={"tenant_id":tenant,"invoice_id":"sre-fixture","amount_cents":2500,"reason":"canary preview"}
    digest=hashlib.sha256(json.dumps(arguments,sort_keys=True).encode()).hexdigest()
    body={"jsonrpc":"2.0","id":1,"method":"tools/call",
          "params":{"name":"billing.preview_credit","arguments":arguments}}
    for _ in range(number):
        status,elapsed=request(base+"/mcp",access,body)
        trace={"trace_id":str(uuid4()),"service":"billing","revision":revision,
               "route":"billing.preview_credit","status_code":status,"duration_ms":elapsed,"input_hash":digest}
        ingest_status,_=request("http://127.0.0.1:8013/traces",ingest_token,trace)
        if ingest_status!=200:
            raise RuntimeError(f"Trace ingestion failed: {ingest_status}")
        samples.append({"status":status,"duration_ms":elapsed})
    times=sorted(x["duration_ms"] for x in samples)
    errors=sum(x["status"]>=500 for x in samples)
    p95=times[int(.95*(len(times)-1))]
    return {"requests":number,"errors":errors,"error_percent":round(errors/number*100,2),
            "p95_ms":p95,"passed":errors==0 and p95<=200,"samples":samples}


def run(project):
    tenant=str(uuid4())
    access=token("sre-probe",tenant,["billing:read"])
    ingest=token("sre-trace-writer",tenant,["eval:ingest"])
    stable=probe("http://127.0.0.1:8001",access,tenant,"stable",ingest)
    if not stable["passed"]:
        raise RuntimeError("Stable billing preview is unhealthy; canary drill aborted")
    result={"environment":"Oracle ARM private Compose canary","tenant":"ephemeral synthetic",
            "policy":{"max_error_percent":0,"max_p95_ms":200},"stable":stable,"scenarios":{}}
    for mode in ("preview-503","preview-slow","off"):
        compose(project,mode,"up")
        try:
            name={"preview-503":"candidate-error","preview-slow":"candidate-slow","off":"candidate-healthy"}[mode]
            metrics=probe("http://127.0.0.1:8016",access,tenant,name,ingest)
            if mode=="off" and not metrics["passed"]:
                raise AssertionError("Healthy candidate failed")
            if mode!="off" and metrics["passed"]:
                raise AssertionError("Faulty candidate escaped release gate")
            result["scenarios"][mode]=metrics
        finally:
            if mode!="off":
                start=time.perf_counter()
                compose(project,mode,"stop")
                result["scenarios"].setdefault(mode,{})["rollback_stop_ms"]=round((time.perf_counter()-start)*1000,2)
                status,_=request("http://127.0.0.1:8001/mcp",access,
                    {"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"billing.preview_credit",
                    "arguments":{"tenant_id":tenant,"invoice_id":"sre-fixture","amount_cents":2500,"reason":"canary preview"}}})
                if status!=200:
                    raise AssertionError("Stable billing was affected by rollback")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--project",default="agentic-platform")
    parser.add_argument("--output",default="artifacts/sre-canary.json")
    args=parser.parse_args()
    data=run(args.project)
    path=root/args.output
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps({"stable":data["stable"]["passed"],"scenarios":{
        key:{"passed":v["passed"],"errors":v["errors"],"p95_ms":v["p95_ms"]}
        for key,v in data["scenarios"].items()}}))
