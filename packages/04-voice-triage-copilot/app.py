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
async def handoff(req:CreditRequest):
    import httpx
    async with httpx.AsyncClient(timeout=5) as client:
        response=await client.post(os.environ["OPS_URL"]+"/start",json=req.model_dump(mode="json"))
        response.raise_for_status()
        return {"workflow_id":response.json()["id"],"next":"preview_and_human_review"}

