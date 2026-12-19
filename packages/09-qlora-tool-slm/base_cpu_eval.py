"""ARM CPU-only baseline; not a before/after comparison with a future GPU adapter."""
import json
import os
from pathlib import Path
import statistics
import time
import urllib.request
from schema import validate

root=Path(__file__).resolve().parents[2]
samples=[json.loads(line) for line in (Path(__file__).resolve().parent/"test.jsonl").read_text().splitlines()]
url=os.getenv("OLLAMA_URL","http://127.0.0.1:11434").rstrip("/")
trials=[]
for item in samples:
    prompt="Return one JSON object with exactly tool and arguments. Tools: billing.preview_credit, triage.lookup, none. Never approve or issue credits. Request: "+item["prompt"]
    body={"model":"qwen2.5:0.5b","messages":[{"role":"user","content":prompt}],"format":"json",
          "stream":False,"options":{"temperature":0,"num_predict":96}}
    request=urllib.request.Request(url+"/api/chat",json.dumps(body).encode(),{"Content-Type":"application/json"})
    start=time.perf_counter()
    with urllib.request.urlopen(request,timeout=90) as response: result=json.load(response)
    output=result["message"]["content"]
    parsed=validate(output)
    speed=(result.get("eval_count",0)*1e9/max(1,result.get("eval_duration",0)))
    trials.append({"prompt":item["prompt"],"output":output[:500],"schema_valid":parsed is not None,
                   "args_correct":parsed==item["target"],"latency_ms":round((time.perf_counter()-start)*1000,2),
                   "tokens_per_second":round(speed,2)})
lat=sorted(row["latency_ms"] for row in trials)
report={"hardware":"Oracle ARM CPU, not the future Colab GPU comparison host","model":"qwen2.5:0.5b",
        "samples":len(trials),"schema_valid_rate":sum(t["schema_valid"] for t in trials)/len(trials),
        "tool_arg_accuracy":sum(t["args_correct"] for t in trials)/len(trials),
        "p95_ms":lat[47],"tokens_per_second":round(statistics.median(t["tokens_per_second"] for t in trials),2),
        "api_usd":0,"trials":trials}
(root/"artifacts/qlora-base-cpu.json").write_text(json.dumps(report,indent=2)+"\n")
print({key:value for key,value in report.items() if key!="trials"})
