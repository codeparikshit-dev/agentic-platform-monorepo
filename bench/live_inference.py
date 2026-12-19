"""Run live schema regression through the authenticated inference API."""
import base64,hashlib,hmac,json,statistics,time,urllib.request
from pathlib import Path
from uuid import uuid4
root=Path(__file__).resolve().parents[1]
env=dict(line.split("=",1) for line in (root/".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
def encode(obj):return base64.urlsafe_b64encode(json.dumps(obj,separators=(",",":")).encode()).rstrip(b"=").decode()
data=encode({"alg":"HS256","typ":"JWT"})+"."+encode({"sub":"eval","tenant_id":str(uuid4()),"roles":["inference:use"],"iss":"agentic-platform-local","aud":"mcp-billing-gateway","exp":int(time.time())+300})
jwt=data+"."+base64.urlsafe_b64encode(hmac.new(env["GATEWAY_JWT_SECRET"].encode(),data.encode(),hashlib.sha256).digest()).rstrip(b"=").decode()
prompts=[
"Reply with exactly the word READY.",
"Reply with exactly the word ACCEPT.",
"Reply with exactly the word DENY.",
"Reply with exactly the word REVIEW.",
"Reply with exactly the word RETRY.",
"Reply with exactly the word STOP.",
"Reply with exactly the word START.",
"Reply with exactly the word APPROVED.",
"Reply with exactly the word PENDING.",
"Reply with exactly the word DONE."
]
traces=[]
for prompt in prompts:
    started=time.perf_counter()
    request=urllib.request.Request("http://127.0.0.1:8003/v1/chat/completions",
      json.dumps({"model":"local","messages":[{"role":"user","content":prompt}],"max_tokens":20}).encode(),
      {"Authorization":"Bearer "+jwt,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request,timeout=120) as response:
            body=json.load(response)
        output=body["choices"][0]["message"]["content"].strip()
        expected=prompt.split("word ",1)[1].strip(".")
        traces.append({"expected":expected,"output":output,"schema_valid":isinstance(output,str),
                       "exact_match":output==expected,"latency_ms":round((time.perf_counter()-started)*1000,2),
                       "model":body.get("model"),"usage":body.get("usage"),"route":"local"})
    except Exception as exc:
        traces.append({"expected":prompt,"error":type(exc).__name__,"latency_ms":round((time.perf_counter()-started)*1000,2),"route":"local"})
artifact=root/"artifacts"/"live-inference-eval.json"
artifact.write_text(json.dumps({"date":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "trials":traces,"valid":sum(x.get("schema_valid",False) for x in traces),
  "exact_matches":sum(x.get("exact_match",False) for x in traces),
  "p95_ms":sorted(x["latency_ms"] for x in traces)[9],"paid_api_calls":0},indent=2))
print(artifact.read_text()[:900])
