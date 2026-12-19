"""Private API for starting, inspecting, pausing and forking replay runs."""
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from auth_shared import authenticate, limit
from adapter import BillingAdapter
from engine import advance, create, details, events, fork

app = FastAPI()
adapter = BillingAdapter()

class Start(BaseModel):
    invoice: str = Field(min_length=1, max_length=100)
    cents: int = Field(gt=0, le=1000000)
    reason: str = Field(min_length=1, max_length=300)
    policy_version: str = "inject_failure"

class Fork(BaseModel):
    after_step: int = Field(ge=0, le=5)
    policy_version: str = "revised_policy"

def scoped(request, role, run_id=None):
    principal = authenticate(request, role)
    limit(principal, request.url.path)
    if run_id and details(run_id)["tenant_id"] != principal.tenant_id:
        raise HTTPException(403, "Tenant mismatch")
    return principal

@app.get("/health")
def health():
    from engine import connection
    with connection() as db: db.execute("SELECT 1")
    return {"ok":True}

@app.post("/runs")
def start(body: Start, request: Request):
    principal = scoped(request,"replay:operate")
    if body.policy_version not in ("inject_failure","revised_policy"):
        raise HTTPException(400,"Unknown policy")
    return {"run_id":create(principal.tenant_id,body.invoice,body.cents,body.reason,body.policy_version)}

@app.get("/runs/{run_id}")
def inspect_run(run_id: str, request: Request):
    scoped(request,"replay:read",run_id)
    return {"run":details(run_id),"events":events(run_id)}

@app.post("/runs/{run_id}/advance")
def step(run_id: str, request: Request):
    scoped(request,"replay:operate",run_id)
    history = events(run_id)
    next_step = max((item["step"] for item in history if item["kind"] in ("completed","reused")),default=0)+1
    if next_step == 2: authenticate(request,"billing:approve")
    return advance(run_id,BillingAdapter(request.headers["authorization"]),request.headers.get("authorization","").removeprefix("Bearer ") if next_step == 2 else None)

@app.post("/runs/{run_id}/fork")
def fork_run(run_id: str, body: Fork, request: Request):
    scoped(request,"replay:operate",run_id)
    try: return {"run_id":fork(run_id,body.after_step,body.policy_version)}
    except ValueError as exc: raise HTTPException(409,str(exc)) from None
