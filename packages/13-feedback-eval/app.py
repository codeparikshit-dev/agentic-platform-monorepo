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
    trace_id: UUID | None = None


class Trace(BaseModel):
    trace_id: UUID
    service: str = Field(pattern="^[a-z0-9_-]{1,40}$")
    revision: str = Field(pattern="^[a-zA-Z0-9_.-]{1,80}$")
    route: str = Field(pattern="^[a-z][a-z0-9_.-]{0,79}$")
    status_code: int = Field(ge=100, le=599)
    duration_ms: float = Field(ge=0, le=300000)
    input_hash: str = Field(pattern="^[0-9a-f]{64}$")


class Retention(BaseModel):
    older_than_days: int = Field(default=30, ge=1, le=365)
    dry_run: bool = True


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
            if body.trace_id and not conn.execute("SELECT 1 FROM feedback_eval.traces WHERE tenant_id=%s AND trace_id=%s",
                (p.tenant_id,body.trace_id)).fetchone():
                raise HTTPException(404,"Trace not found")
            conn.execute("""INSERT INTO feedback_eval.cases
                (tenant_id,case_id,prompt_version,model_version,input_hash,expected_label,trace_id)
                VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                (p.tenant_id,body.case_id,body.prompt_version,body.model_version,body.input_hash,body.expected_label,body.trace_id))
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409,"Case already exists") from None
    return {"case_id":body.case_id}


@app.post("/traces")
def ingest_trace(body: Trace, request: Request):
    p = authenticate(request,"eval:ingest")
    limit(p,"eval:ingest")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        inserted = conn.execute("""INSERT INTO feedback_eval.traces
            (tenant_id,trace_id,service,revision,route,status_code,duration_ms,input_hash)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING trace_id""",
            (p.tenant_id,body.trace_id,body.service,body.revision,body.route,body.status_code,body.duration_ms,body.input_hash)).fetchone()
        if not inserted:
            existing=conn.execute("""SELECT service,revision,route,status_code,duration_ms,input_hash
                FROM feedback_eval.traces WHERE tenant_id=%s AND trace_id=%s""",(p.tenant_id,body.trace_id)).fetchone()
            if existing!=(body.service,body.revision,body.route,body.status_code,round(body.duration_ms,3),body.input_hash):
                # Decimal equality with float is unreliable; compare the stored
                # numeric after scaling to its declared millisecond precision.
                if not existing or existing[:4]!=(body.service,body.revision,body.route,body.status_code) or float(existing[4])!=round(body.duration_ms,3) or existing[5]!=body.input_hash:
                    raise HTTPException(409,"Trace ID reused with different content")
    return {"trace_id":body.trace_id,"replayed":not bool(inserted)}


@app.get("/traces/{trace_id}")
def trace_detail(trace_id: UUID, request: Request):
    p=authenticate(request,"eval:read")
    limit(p,"eval:read")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        row=conn.execute("""SELECT service,revision,route,status_code,duration_ms,input_hash,observed_at
            FROM feedback_eval.traces WHERE tenant_id=%s AND trace_id=%s""",(p.tenant_id,trace_id)).fetchone()
        if not row:
            raise HTTPException(404,"Trace not found")
        cases=conn.execute("""SELECT c.case_id,c.model_version,count(l.label),
            count(DISTINCT l.label) FROM feedback_eval.cases c LEFT JOIN feedback_eval.labels l
            ON l.tenant_id=c.tenant_id AND l.case_id=c.case_id
            WHERE c.tenant_id=%s AND c.trace_id=%s GROUP BY c.case_id,c.model_version""",
            (p.tenant_id,trace_id)).fetchall()
    return {"trace_id":trace_id,"service":row[0],"revision":row[1],"route":row[2],
        "status_code":row[3],"duration_ms":float(row[4]),"input_hash":row[5],
        "observed_at":row[6],"cases":[{"case_id":x[0],"model_version":x[1],
        "label_count":x[2],"reviewers_agree":x[2]>=2 and x[3]==1} for x in cases]}


@app.get("/trends")
def trends(request: Request):
    p=authenticate(request,"eval:read")
    limit(p,"eval:read")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        rows=conn.execute("""SELECT revision,count(*),
            round((avg((status_code>=500)::int)*100)::numeric,2),
            round((percentile_cont(.95) WITHIN GROUP (ORDER BY duration_ms))::numeric,2)
            FROM feedback_eval.traces WHERE tenant_id=%s AND observed_at>now()-interval '30 days'
            GROUP BY revision ORDER BY revision""",(p.tenant_id,)).fetchall()
    return {"revisions":[{"revision":r[0],"requests":r[1],"error_percent":float(r[2]),"p95_ms":float(r[3])} for r in rows]}


@app.delete("/traces/{trace_id}")
def delete_trace(trace_id: UUID, request: Request):
    p=authenticate(request,"eval:delete")
    limit(p,"eval:delete")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("UPDATE feedback_eval.cases SET trace_id=NULL WHERE tenant_id=%s AND trace_id=%s",(p.tenant_id,trace_id))
        deleted=conn.execute("DELETE FROM feedback_eval.traces WHERE tenant_id=%s AND trace_id=%s RETURNING trace_id",
            (p.tenant_id,trace_id)).fetchone()
        if not deleted:
            raise HTTPException(404,"Trace not found")
        conn.execute("INSERT INTO feedback_eval.trace_deletions(deletion_id,tenant_id,trace_id,deleted_count,actor) VALUES(%s,%s,%s,1,%s)",
            (uuid4(),p.tenant_id,trace_id,p.sub))
    return {"deleted":True}


@app.post("/retention")
def retention(body: Retention, request: Request):
    p=authenticate(request,"eval:delete")
    limit(p,"eval:delete")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        count=conn.execute("""SELECT count(*) FROM feedback_eval.traces
            WHERE tenant_id=%s AND observed_at<now()-(%s * interval '1 day')""",
            (p.tenant_id,body.older_than_days)).fetchone()[0]
        if not body.dry_run and count:
            conn.execute("""UPDATE feedback_eval.cases SET trace_id=NULL WHERE tenant_id=%s AND trace_id IN
                (SELECT trace_id FROM feedback_eval.traces WHERE tenant_id=%s AND observed_at<now()-(%s * interval '1 day'))""",
                (p.tenant_id,p.tenant_id,body.older_than_days))
            conn.execute("""DELETE FROM feedback_eval.traces WHERE tenant_id=%s
                AND observed_at<now()-(%s * interval '1 day')""",(p.tenant_id,body.older_than_days))
            conn.execute("INSERT INTO feedback_eval.trace_deletions(deletion_id,tenant_id,deleted_count,actor) VALUES(%s,%s,%s,%s)",
                (uuid4(),p.tenant_id,count,p.sub))
    return {"dry_run":body.dry_run,"eligible":count,"deleted":0 if body.dry_run else count}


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
