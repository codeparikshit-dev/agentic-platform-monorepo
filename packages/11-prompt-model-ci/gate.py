"""Compare PR and main prompts on one Ollama model and one runner."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import time
import urllib.request

root=Path(__file__).resolve().parents[2]
relative="packages/11-prompt-model-ci/prompt.txt"
parser=argparse.ArgumentParser()
parser.add_argument("--candidate",default=str(root/relative))
parser.add_argument("--baseline-ref",default="origin/main")
parser.add_argument("--baseline-file")
parser.add_argument("--output",default=str(root/"artifacts/prompt-ci-report.json"))
args=parser.parse_args()
candidate=Path(args.candidate).read_text()
if args.baseline_file:
    baseline=Path(args.baseline_file).read_text()
else:
    baseline=subprocess.check_output(["git","show",f"{args.baseline_ref}:{relative}"],cwd=root,text=True)
docs={row["id"]:row for row in (json.loads(line) for line in (root/"packages/07-hybrid-rag/data/corpus.jsonl").read_text().splitlines())}
golden=[json.loads(line) for line in (root/"packages/07-hybrid-rag/data/golden.jsonl").read_text().splitlines()][:12]
ollama=os.getenv("OLLAMA_URL","http://127.0.0.1:11434").rstrip("/")
model=os.getenv("CI_MODEL","qwen2.5:0.5b")

def infer(template,item):
    text=template.replace("<<SOURCE_ID>>",item["source_id"]).replace("<<QUESTION>>",item["query"]).replace("<<EVIDENCE>>",docs[item["source_id"]]["text"])
    payload={"model":model,"messages":[{"role":"user","content":text}],"format":"json","stream":False,
             "options":{"temperature":0,"num_predict":128}}
    request=urllib.request.Request(ollama+"/api/chat",json.dumps(payload).encode(),{"Content-Type":"application/json"})
    started=time.perf_counter()
    with urllib.request.urlopen(request,timeout=90) as response: result=json.load(response)
    elapsed=(time.perf_counter()-started)*1000
    output=result["message"]["content"]
    try:
        parsed=json.loads(output)
        schema=isinstance(parsed,dict) and set(parsed)=={"answer","source_id"} and all(isinstance(x,str) for x in parsed.values())
    except json.JSONDecodeError:
        parsed={};schema=False
    answer=parsed.get("answer","") if schema else ""
    faithful=schema and parsed["source_id"]==item["source_id"] and len(answer)>=5 and answer.lower() in item["answer_span"].lower()
    complete=faithful and answer==item["answer_span"]
    return {"source_id":item["source_id"],"schema_valid":schema,"faithful":faithful,
            "complete":complete,"latency_ms":round(elapsed,2),"output":output[:500]}

# Warm the local model before measuring either prompt.
infer(baseline,golden[0])
trials={"baseline":[],"candidate":[]}
for index,item in enumerate(golden):
    pair=(("baseline",baseline),("candidate",candidate))
    for name,template in (pair if index%2==0 else reversed(pair)):
        trials[name].append(infer(template,item))

def summary(items):
    lat=sorted(item["latency_ms"] for item in items)
    return {"schema_pass_rate":sum(item["schema_valid"] for item in items)/len(items),
            "faithfulness_rate":sum(item["faithful"] for item in items)/len(items),
            "complete_answer_rate":sum(item["complete"] for item in items)/len(items),
            "p50_ms":statistics.median(lat),"p95_ms":lat[11],"trials":items}

base=summary(trials["baseline"]);cand=summary(trials["candidate"])
checks={"schema":cand["schema_pass_rate"]+0.05>=base["schema_pass_rate"],
        "faithfulness":cand["faithfulness_rate"]+0.05>=base["faithfulness_rate"],
        "p95_latency":cand["p95_ms"]<=base["p95_ms"]*1.5+100}
report={"model":model,"sample_count":len(golden),"baseline_ref":args.baseline_ref if not args.baseline_file else args.baseline_file,
        "candidate_path":args.candidate,"api_usd":0,"baseline":base,"candidate":cand,
        "checks":checks,"passed":all(checks.values()),"limits":"Synthetic documents; local model and host-dependent latency."}
output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({"baseline":{k:v for k,v in base.items() if k!="trials"},
                  "candidate":{k:v for k,v in cand.items() if k!="trials"},"checks":checks}))
raise SystemExit(0 if report["passed"] else 1)
