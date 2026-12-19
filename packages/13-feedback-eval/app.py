"""Tenant-scoped review ledger and conservative canary decision."""
import os
from uuid import UUID, uuid4

import psycopg
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from auth_shared import authenticate, limit

app = FastAPI()


class Case(BaseModel):
    case_id: UUID
    prompt_version: str = Field(min_length=1, max_length=80)
    model_version: str = Field(min_length=1, max_length=80)
    input_hash: str = Field(pattern="^[0-9a-f]{64}$")
    expected_label: str = Field(min_length=1, max_length=80)


class Label(BaseModel):
    case_id: UUID
    label: str = Field(pattern="^(correct|incorrect)$")


class Gate(BaseModel):
    candidate: str
    baseline: str
    min_cases: int = Field(default=10, ge=10)
    max_accuracy_drop: float = Field(default=0.02, ge=0, le=0.2)


@app.get("/health")
def health():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("SELECT 1")
    return {"status":"ok"}


@app.post("/cases")
def add_case(body: Case, request: Request):
    p = authenticate(request,"eval:write")
    limit(p,"eval:write")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        try:
            conn.execute("INSERT INTO feedback_eval.cases VALUES(%s,%s,%s,%s,%s,%s,now())",
                (p.tenant_id,body.case_id,body.prompt_version,body.model_version,body.input_hash,body.expected_label))
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409,"Case already exists") from None
    return {"case_id":body.case_id}


@app.post("/labels")
def label(body: Label, request: Request):
    p = authenticate(request,"eval:review")
    limit(p,"eval:review")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        found = conn.execute("SELECT 1 FROM feedback_eval.cases WHERE tenant_id=%s AND case_id=%s",
                             (p.tenant_id,body.case_id)).fetchone()
        if not found:
            raise HTTPException(404,"Case not found")
        try:
            conn.execute("INSERT INTO feedback_eval.labels(tenant_id,case_id,reviewer,label) VALUES(%s,%s,%s,%s)",
                         (p.tenant_id,body.case_id,p.sub,body.label))
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409,"Reviewer already labeled case") from None
    return {"case_id":body.case_id,"reviewer":p.sub}


def metrics(conn, tenant, version):
    rows = conn.execute("""SELECT c.case_id, array_agg(l.label ORDER BY l.reviewer) AS labels
      FROM feedback_eval.cases c LEFT JOIN feedback_eval.labels l
      ON c.tenant_id=l.tenant_id AND c.case_id=l.case_id
      WHERE c.tenant_id=%s AND c.model_version=%s
      GROUP BY c.case_id""",(tenant,version)).fetchall()
    count = len(rows)
    reviewed = [labels for _,labels in rows if len(labels) >= 2 and None not in labels]
    agreed = [labels for labels in reviewed if len(set(labels)) == 1]
    correct = sum(labels[0] == "correct" for labels in agreed)
    return {"total":count,"reviewed":len(reviewed),"agreed":len(agreed),
            "agreement_rate":len(agreed)/len(reviewed) if reviewed else 0,
            "accuracy":correct/len(agreed) if agreed else 0}


@app.post("/gate")
def gate(body: Gate, request: Request):
    p = authenticate(request,"eval:gate")
    limit(p,"eval:gate")
    if body.candidate == body.baseline:
        raise HTTPException(400,"Candidate and baseline must differ")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        candidate = metrics(conn,p.tenant_id,body.candidate)
        baseline = metrics(conn,p.tenant_id,body.baseline)
        passed = all(m["total"] >= body.min_cases and m["reviewed"] == m["total"]
                     and m["agreement_rate"] >= .9 for m in (candidate,baseline))
        passed = passed and candidate["accuracy"] >= baseline["accuracy"] - body.max_accuracy_drop
        decision = "pass" if passed else "block"
        conn.execute("""INSERT INTO feedback_eval.gates(tenant_id,candidate,baseline,decision,agreement_rate,accuracy,sample_count)
            VALUES(%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (tenant_id,candidate) DO UPDATE SET baseline=EXCLUDED.baseline,decision=EXCLUDED.decision,
              agreement_rate=EXCLUDED.agreement_rate,accuracy=EXCLUDED.accuracy,sample_count=EXCLUDED.sample_count,created_at=now()""",
            (p.tenant_id,body.candidate,body.baseline,decision,candidate["agreement_rate"],candidate["accuracy"],candidate["total"]))
    return {"decision":decision,"candidate":candidate,"baseline":baseline,
            "max_accuracy_drop":body.max_accuracy_drop}
