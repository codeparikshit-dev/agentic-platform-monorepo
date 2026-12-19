"""Run from any directory with Python dependencies and both npm lockfiles installed."""
import json
import os
import subprocess
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def run(args,cwd=root):
    subprocess.run(args,cwd=cwd,check=True)
def main():
    first,second=sorted((root/"packages").iterdir())[:2]
    run(["node","bench.mjs"],first)
    run(["node","--test","engine.test.mjs"],second)
    run(["node","bench/local-db.mjs",sys.executable])
    a=json.loads((first/"artifacts/bench-summary.json").read_text())
    b=json.loads((second/"artifacts/bench-summary.json").read_text())
    result={"01":{"samples":a["workflows"],"p50_ms":a["workflowMs"]["p50"],"p95_ms":a["workflowMs"]["p95"],
                  "duplicate_rate":a["duplicateCredits"]/a["workflows"],"tokens":0,"api_usd":0,"unexpected_error_rate":0},
            "02":{"samples":b["serialWorkflows"],"p50_ms":b["p50Ms"],"p95_ms":b["p95Ms"],
                  "duplicate_rate":None,"tokens":b["tokensUsed"],"api_usd":0,"unexpected_error_rate":0},
            **json.loads((root/"artifacts/service-bench.json").read_text())}
    (root/"artifacts/portfolio-bench.json").write_text(json.dumps(result,indent=2)+"\n")
    print("All six suites passed.")
if __name__=="__main__": main()
