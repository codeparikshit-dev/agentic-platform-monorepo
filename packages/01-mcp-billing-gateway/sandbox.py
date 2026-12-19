import os
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi import FastAPI, Header, HTTPException

app = FastAPI()

@app.get("/health")
def health():
    return {"ok":True}

@app.get("/credits")
def lookup(idempotency_key:str=Header()):
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        row=db.execute("select credit_id,payload from billing_gateway.sandbox where key=%s",(idempotency_key,)).fetchone()
    if row is None:
        raise HTTPException(404)
    return {"credit_id":str(row[0]),"payload":row[1],"key":idempotency_key}

@app.post("/credits")
def post(payload:dict,idempotency_key:str=Header()):
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute("insert into billing_gateway.sandbox values (%s,%s,%s) on conflict(key) do nothing",
                   (idempotency_key,uuid4(),Jsonb(payload)))
    receipt=lookup(idempotency_key)
    if receipt["payload"]!=payload:
        raise HTTPException(409)
    return receipt
