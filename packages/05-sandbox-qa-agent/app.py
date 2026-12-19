from auth_shared import authenticate, limit
from fastapi import Request, Depends, HTTPException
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



def authorized(request: Request):
    principal=authenticate(request, "qa:run")
    limit(principal, request.url.path)
    return principal

@app.middleware("http")
async def security(request, call_next):
    if request.url.path != "/health":
        try:
            authorized(request)
            if request.url.path.startswith("/devices/"):
                principal=authenticate(request, "spatial:write" if request.method=="POST" else "spatial:read")
                device=request.url.path.split("/")[2]
                if device != principal.tenant_id:
                    from fastapi.responses import JSONResponse
                    return JSONResponse({"detail":"Device scope mismatch"},status_code=403)
        except HTTPException as exc:
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail":exc.detail},status_code=exc.status_code,headers=exc.headers)
    return await call_next(request)
