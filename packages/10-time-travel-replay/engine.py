"""Append-only six-step workflow that forks without repeating earlier effects."""
import hashlib
import os
from uuid import UUID, uuid4
import psycopg
from psycopg.types.json import Jsonb

def connection():
    return psycopg.connect(os.environ["DATABASE_URL"])

def create(tenant_id, invoice, cents, reason, policy_version="inject_failure"):
    run_id = uuid4()
    with connection() as db:
        db.execute("INSERT INTO workflow_replay.runs(id,root_id,tenant_id,invoice,cents,reason,policy_version) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                   (run_id, run_id, tenant_id, invoice, cents, reason, policy_version))
    return str(run_id)

def details(run_id):
    with connection() as db:
        row = db.execute("SELECT id,root_id,parent_id,fork_after,tenant_id,invoice,cents,reason,policy_version FROM workflow_replay.runs WHERE id=%s",
                         (UUID(str(run_id)),)).fetchone()
        if not row: raise ValueError("Unknown run")
        keys = ("id","root_id","parent_id","fork_after","tenant_id","invoice","cents","reason","policy_version")
        return {key: str(value) if isinstance(value, UUID) else value for key, value in zip(keys,row)}

def events(run_id):
    with connection() as db:
        rows = db.execute("SELECT seq,step,kind,payload FROM workflow_replay.events WHERE run_id=%s ORDER BY seq",
                          (UUID(str(run_id)),)).fetchall()
    return [{"seq": seq,"step": step,"kind": kind,"payload": payload} for seq,step,kind,payload in rows]

def advance(run_id, adapter, human_token=None):
    run_id = UUID(str(run_id))
    with connection() as db:
        with db.transaction():
            db.execute("SELECT pg_advisory_xact_lock(hashtext(%s),0)",(str(run_id),))
            row = db.execute("SELECT id,root_id,tenant_id,invoice,cents,reason,policy_version FROM workflow_replay.runs WHERE id=%s",
                             (run_id,)).fetchone()
            if not row: raise ValueError("Unknown run")
            keys = ("id","root_id","tenant_id","invoice","cents","reason","policy_version")
            run = dict(zip(keys,row))
            history = db.execute("SELECT step,kind,payload FROM workflow_replay.events WHERE run_id=%s ORDER BY seq",(run_id,)).fetchall()
            prior = {step: payload for step,kind,payload in history if kind in ("completed","reused")}
            step = max(prior, default=0) + 1
            if step > 6: return {"state":"done","step":6}
            if any(s == step and kind == "failed" for s,kind,_ in history):
                return {"state":"failed","step":step,"fork_required":True}
            db.execute("SELECT pg_advisory_xact_lock(hashtext(%s),%s)",(str(run["root_id"]),step))
            if step <= 3:
                receipt = db.execute("SELECT receipt FROM workflow_replay.effects WHERE root_id=%s AND step=%s",
                                     (run["root_id"],step)).fetchone()
                if receipt:
                    result = receipt[0]
                    kind = "reused"
                else:
                    effect_key = hashlib.sha256(f"{run['root_id']}:{step}".encode()).hexdigest()
                    result = adapter(step, run, prior, human_token, effect_key)
                    db.execute("INSERT INTO workflow_replay.effects(root_id,step,effect_key,receipt) VALUES(%s,%s,%s,%s)",
                               (run["root_id"],step,effect_key,Jsonb(result)))
                    kind = "completed"
            elif step == 4 and run["policy_version"] == "inject_failure":
                result = {"error":"injected failure at step 4"}
                kind = "failed"
            else:
                result = {"policy":run["policy_version"],"step":step,"status":"ok"}
                kind = "completed"
            db.execute("INSERT INTO workflow_replay.events(run_id,step,kind,payload) VALUES(%s,%s,%s,%s)",
                       (run_id,step,kind,Jsonb(result)))
            return {"state":"failed" if kind == "failed" else ("done" if step == 6 else "running"),
                    "step":step,"kind":kind,"result":result}

def fork(run_id, after_step, policy_version):
    parent = UUID(str(run_id))
    if not 0 <= after_step <= 5 or policy_version not in ("inject_failure","revised_policy"):
        raise ValueError("Invalid fork")
    child = uuid4()
    with connection() as db:
        with db.transaction():
            row = db.execute("SELECT root_id,tenant_id,invoice,cents,reason FROM workflow_replay.runs WHERE id=%s",(parent,)).fetchone()
            if not row: raise ValueError("Unknown parent")
            completed = db.execute("SELECT step,payload FROM workflow_replay.events WHERE run_id=%s AND kind IN('completed','reused') AND step<=%s ORDER BY seq",
                                   (parent,after_step)).fetchall()
            if [step for step,_ in completed] != list(range(1,after_step+1)):
                raise ValueError("Cannot fork past an incomplete step")
            db.execute("INSERT INTO workflow_replay.runs(id,root_id,parent_id,fork_after,tenant_id,invoice,cents,reason,policy_version) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                       (child,row[0],parent,after_step,*row[1:],policy_version))
            for step,payload in completed:
                db.execute("INSERT INTO workflow_replay.events(run_id,step,kind,payload) VALUES(%s,%s,'reused',%s)",
                           (child,step,Jsonb(payload)))
    return str(child)
