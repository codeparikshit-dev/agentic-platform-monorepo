import hashlib
from pydantic import BaseModel, Field
import sys
import subprocess
from pathlib import Path
from fastapi import FastAPI
app=FastAPI()
suite=Path(__file__).with_name("smoke.py")

@app.get("/health")
def health(): return {"ok":True}

@app.post("/run")
def run():
    # Fixed, shipped suite. The HTTP caller cannot select a command or filesystem path.
    p=subprocess.run([sys.executable,"-I","-B",str(suite)],capture_output=True,timeout=10)
    return {"passed":p.returncode==0,"exit_code":p.returncode,
            "suite_sha256":hashlib.sha256(suite.read_bytes()).hexdigest(),
            "output":(p.stdout+p.stderr).decode()[:1024]}


class Candidate(BaseModel):
    diff:str=Field(max_length=65536)

@app.post("/review")
def review_candidate(candidate:Candidate):
    from policy import review

    findings=review(candidate.diff)
    evidence={"diff_sha256":hashlib.sha256(candidate.diff.encode()).hexdigest(),"findings":findings}
    return {**evidence,"passed":False} if findings else {**evidence,**run()}

