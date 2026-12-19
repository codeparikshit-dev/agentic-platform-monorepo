"""Drive the ops API through the billing adapter and sandbox on loopback sockets."""
import os
import time
import jwt
import secrets
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4
import httpx
import psycopg
from psycopg import sql
from urllib.parse import urlsplit, urlunsplit

def test_flow():
    root=Path(__file__).resolve().parents[1]
    billing=next((root/"packages").glob("01-*"))
    revenue=next((root/"packages").glob("02-*"))
    tenant=str(uuid4())
    secret=secrets.token_hex(32)
    os.environ["GATEWAY_JWT_SECRET"]=secret
    def token(subject,roles,tenant_id=tenant):
        return jwt.encode(dict(sub=subject,tenant_id=tenant_id,roles=roles,
            iss="agentic-platform-local",aud="mcp-billing-gateway",exp=int(time.time())+300),secret,algorithm="HS256")
    service=token("revenue",["billing:read","billing:issue","revenue:operate"])
    human=token("lead",["billing:approve","revenue:operate"])
    credentials={}
    address=urlsplit(os.environ["DATABASE_URL"])
    grants=(root/"infra/postgres/init/010_roles.sh").read_text().split("<<'SQL'")[-1].split("\nSQL")[0]
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        for role in ("billing","sandbox","revenue","triage","spatial"):
            password=uuid4().hex
            db.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role),sql.Literal(password)))
            credentials[role]=urlunsplit((address.scheme,f"{role}:{password}@{address.hostname}:{address.port}",address.path,"",""))
        db.execute(grants)
    with psycopg.connect(credentials["revenue"]) as db:
        try:
            db.execute("SELECT credit_id FROM billing.ledger")
        except psycopg.errors.InsufficientPrivilege:
            db.rollback()
        else:
            raise AssertionError("Revenue role could read billing ledger")
    def port():
        with socket.socket() as s:
            s.bind(("127.0.0.1",0))
            return str(s.getsockname()[1])
    def stop(process):
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)
    with ExitStack() as stack:
        def start(command,cwd,p,env):
            process=subprocess.Popen(command,cwd=cwd,env={**os.environ,**env})
            stack.callback(stop,process)
            url="http://127.0.0.1:"+p
            with httpx.Client(timeout=1) as client:
                for _ in range(200):
                    if process.poll() is not None: raise RuntimeError("Service exited")
                    try:
                        if client.get(url+"/health").status_code==200: return url
                    except httpx.HTTPError: pass
                    time.sleep(.1)
            raise TimeoutError(url)
        def uvicorn(module,env):
            p=port()
            return start([sys.executable,"-m","uvicorn",module+":app","--port",p,"--log-level","warning"],billing,p,env)
        provider=uvicorn("sandbox",{"DATABASE_URL":credentials["sandbox"]})
        endpoint=uvicorn("app",{"SANDBOX_URL":provider,"DATABASE_URL":credentials["billing"]})
        p=port()
        ops=start(["node","server.mjs"],revenue,p,{"DATABASE_URL":credentials["revenue"],"PORT":p,"BIND_HOST":"127.0.0.1","GATEWAY_URL":endpoint+"/mcp","GATEWAY_JWT_SECRET":secret})
        with httpx.Client(base_url=ops) as client:
            def post(path,data):
                r=client.post(path,json=data,headers={"Authorization":"Bearer "+service})
                r.raise_for_status()
                return r.json()
            w=post("/start",{"tenant":tenant,"invoice":"inv-local","cents":2500,"reason":"SLA"})
            state=post("/tick",w)
            assert state["state"]=="awaiting_review"
            assert client.post("/review",json={**w,"digest":"changed","accept":True},headers={"Authorization":"Bearer "+service}).status_code==403
            assert client.post("/status",json=w,headers={"Authorization":"Bearer "+token("other",["revenue:operate"],str(uuid4()))}).status_code==403
            review=client.post("/review",json={**w,"digest":state["digest"],"accept":True},headers={"Authorization":"Bearer "+human})
            review.raise_for_status()
            assert post("/status",w)["state"]=="issue"
            receipt=post("/tick",w)
            assert receipt["state"]=="done" and receipt["credit_id"]
            assert post("/tick",w)["credit_id"]==receipt["credit_id"]
    print("HTTP workflow passed: ops -> billing -> sandbox")

