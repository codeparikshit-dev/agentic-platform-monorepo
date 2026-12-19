"""Local JSON-RPC tool adapter for the verified SQL contract."""
import os
from uuid import UUID
import httpx
import psycopg
from fastapi import FastAPI, HTTPException
from psycopg.types.json import Jsonb

app = FastAPI()

def sql(query, args=()):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        return conn.execute(query, args).fetchone()[0]

@app.get("/health")
def health():
    return {"database": sql("select 1")}

@app.post("/mcp")
def tool(body: dict):
    rid = body.get("id")
    try:
        if body.get("method") != "tools/call":
            raise ValueError("expected tools/call")
        params = body["params"]
        args = params["arguments"]
        name = params["name"]
        tenant = UUID(args["tenant_id"])
        if name in ("billing.preview_credit", "billing.approve_credit"):
            fields = (tenant, args["invoice_id"], args.get("currency","USD"), args["amount_cents"], args["reason"])
            if type(fields[3]) is not int or fields[3] <= 0:
                raise ValueError("invalid amount")
            if name.endswith("preview_credit"):
                result = {"preview_hash": sql("select encode(billing.payload_hash(%s,%s,%s,%s,%s),'hex')", fields)}
            else:
                approval = UUID(args["approval_id"])
                key = sql("select billing.approve(%s,%s,%s,%s,%s,%s,%s,%s)",
                          (tenant, approval, *fields[1:], bytes.fromhex(args["preview_hash"]), args["approved_by"]))
                result = {"idempotency_key": key}
        elif name == "billing.issue_credit":
            result = issue(tenant, args)
        else:
            raise ValueError("unknown tool")
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"json","json":result}]}}
    except (KeyError, ValueError, psycopg.Error, httpx.HTTPError, RuntimeError) as exc:
        return {"jsonrpc":"2.0","id":rid,"error":{"code":-32000,"message":type(exc).__name__}}

def issue(tenant, args):
    approval = UUID(args["approval_id"])
    key = args["idempotency_key"]
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        row = conn.execute("select payload_sha256,amount_cents from billing.approvals where tenant_id=%s and approval_id=%s",
                           (tenant, approval)).fetchone()
    if not row or args.get("amount_cents", row[1]) != row[1]:
        raise ValueError("approval mismatch")
    cmd = sql("select billing.claim(%s,%s,%s,%s)", (tenant, approval, key, row[0]))
    if cmd["action"] == "REPLAY":
        return {"credit_id":cmd["credit_id"],"replay":True}
    if cmd["action"] not in ("POST","LOOKUP"):
        raise RuntimeError(cmd["action"])
    url = os.environ["SANDBOX_URL"] + "/credits"
    payload = {k:cmd[k] for k in ("invoice","currency","amount_cents","reason")}
    headers = {"Idempotency-Key":key}
    try:
        with httpx.Client(timeout=4) as client:
            response = client.get(url, headers=headers) if cmd["action"]=="LOOKUP" else None
            if response is None or response.status_code == 404:
                response = client.post(url,headers=headers,json=payload)
            response.raise_for_status()
            receipt = response.json()
            if receipt["payload"] != payload or receipt["key"] != key:
                raise ValueError("mismatched receipt")
            credit = str(UUID(receipt["credit_id"]))
    except (httpx.HTTPError, ValueError, KeyError):
        sql("select billing.finish(%s,%s,%s,'UNCERTAIN')",(tenant,approval,cmd["attempt"]))
        raise
    sql("select billing.finish(%s,%s,%s,'POSTED',%s)",(tenant,approval,cmd["attempt"],credit))
    return {"credit_id":credit}
