"""Private authenticated tool firewall in front of the billing gateway."""
import os
from uuid import UUID
import httpx
import psycopg
from fastapi import FastAPI, HTTPException, Request
from auth_shared import authenticate, limit
from policy import inspect, validate_tool

app = FastAPI()
ROLES = {"billing.preview_credit": "billing:read", "billing.approve_credit": "billing:approve",
         "billing.issue_credit": "billing:issue"}

@app.get("/health")
def health():
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute("SELECT 1")
    return {"ok": True}

@app.post("/inspect")
def inspect_route(body: dict, request: Request):
    principal = authenticate(request, "firewall:inspect")
    limit(principal, "/inspect")
    return inspect(body.get("text"))

@app.post("/mcp")
def guarded_tool(body: dict, request: Request):
    if body.get("method") != "tools/call":
        raise HTTPException(400, "Expected tools/call")
    params = body.get("params") or {}
    name = params.get("name")
    if name not in ROLES:
        raise HTTPException(400, "Unknown tool")
    principal = authenticate(request, ROLES[name])
    limit(principal, name)
    args = params.get("arguments") or {}
    denial = validate_tool(name, args, principal)
    if denial:
        raise HTTPException(403, denial)
    if name == "billing.approve_credit":
        try: UUID(args["approval_id"])
        except (KeyError, ValueError): raise HTTPException(400, "Invalid approval ID") from None
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            row = db.execute("SELECT 1 FROM tool_firewall.previews WHERE tenant_id=%s AND preview_hash=%s",
                             (principal.tenant_id, args.get("preview_hash"))).fetchone()
        if not row:
            raise HTTPException(403, "Preview must pass firewall first")
    if name == "billing.issue_credit":
        try: approval_id = UUID(args["approval_id"])
        except (KeyError, ValueError): raise HTTPException(400, "Invalid approval ID") from None
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            row = db.execute("SELECT idempotency_key FROM tool_firewall.approvals WHERE tenant_id=%s AND approval_id=%s",
                             (principal.tenant_id, approval_id)).fetchone()
        if not row or row[0] != args.get("idempotency_key"):
            raise HTTPException(403, "Approval must pass firewall first")
    with httpx.Client(timeout=10) as client:
        try:
            upstream = client.post(os.environ["BILLING_URL"], json=body,
                                   headers={"Authorization": request.headers["authorization"]})
            upstream.raise_for_status()
            reply = upstream.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(502, "Billing gateway unavailable") from None
    if reply.get("error"):
        return reply
    try:
        result = reply["result"]["content"][0]["json"]
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            if name == "billing.preview_credit":
                db.execute("INSERT INTO tool_firewall.previews(tenant_id,preview_hash) VALUES(%s,%s) ON CONFLICT DO NOTHING",
                           (principal.tenant_id, result["preview_hash"]))
            elif name == "billing.approve_credit":
                db.execute("INSERT INTO tool_firewall.approvals(tenant_id,approval_id,preview_hash,idempotency_key) VALUES(%s,%s,%s,%s) ON CONFLICT (tenant_id,approval_id) DO NOTHING",
                           (principal.tenant_id, UUID(args["approval_id"]), args["preview_hash"], result["idempotency_key"]))
    except (KeyError, ValueError, psycopg.Error):
        raise HTTPException(502, "Tool receipt could not be recorded") from None
    return reply
