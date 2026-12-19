from auth_shared import authenticate, limit
from fastapi import Request, Depends, HTTPException
from uuid import UUID
import os
import psycopg
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
app=FastAPI()

class Message(BaseModel):
    contact:str=Field(min_length=1,max_length=100)
    transcript:str=Field(min_length=1,max_length=2000)

def classify(transcript):
    words=transcript.lower().split()
    if any(w in transcript.lower() for w in ("refund","credit","human","urgent")):
        return "human_review"
    return "clarify" if len(words)<3 else "support_queue"

@app.get("/health")
def health(): return {"ok":True}

@app.post("/triage")
def triage(msg:Message):
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        row=db.execute("select crm_id from triage_copilot.contacts where contact=%s",(msg.contact,)).fetchone()
    return {"crm_id":row[0] if row else None,"route":classify(msg.transcript) if row else "human_review"}

@app.websocket("/ws")
async def stream(ws:WebSocket):
    import asyncio
    try:
        principal=authenticate(ws, "triage:read")
        limit(principal,"/ws")
    except HTTPException:
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        while True:
            msg=Message.model_validate(await ws.receive_json())
            await ws.send_json(await asyncio.to_thread(triage,msg))
    except WebSocketDisconnect:
        return

class CreditRequest(BaseModel):
    tenant:UUID
    invoice:str=Field(min_length=1,max_length=200)
    cents:int=Field(gt=0,le=1000000)
    reason:str=Field(min_length=1,max_length=500)

@app.post("/handoff/credit")
async def handoff(req:CreditRequest, request:Request):
    principal=authenticate(request,"triage:handoff")
    if str(req.tenant)!=principal.tenant_id: raise HTTPException(403,"Tenant mismatch")
    import httpx
    async with httpx.AsyncClient(timeout=5) as client:
        response=await client.post(os.environ["OPS_URL"]+"/start",json=req.model_dump(mode="json"),headers={"Authorization":request.headers["authorization"]})
        response.raise_for_status()
        return {"workflow_id":response.json()["id"],"next":"preview_and_human_review"}



def authorized(request: Request):
    principal=authenticate(request, "triage:read")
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
