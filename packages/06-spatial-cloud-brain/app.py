from auth_shared import authenticate, limit
from fastapi import Request, Depends, HTTPException
import os
import psycopg
from uuid import UUID
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb
app=FastAPI()
class Memory(BaseModel):
    event_id:UUID
    text:str=Field(min_length=1,max_length=2048)
    position:tuple[float,float,float]

@app.get("/health")
def health(): return {"ok":True}

@app.post("/devices/{device}/events")
def append(device:UUID,event:Memory):
    payload=event.model_dump(mode="json",exclude={"event_id"})
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))",(str(device),))
        db.execute("insert into spatial_brain.events(device,id,payload) values (%s,%s,%s) on conflict(device,id) do nothing",
                   (device,event.event_id,Jsonb(payload)))
        cursor,stored=db.execute("select seq,payload from spatial_brain.events where device=%s and id=%s",
                                  (device,event.event_id)).fetchone()
        if stored!=payload: raise HTTPException(409,"Event ID reused with different data")
        return {"cursor":cursor}

@app.get("/devices/{device}/events")
def sync(device:UUID,after:int=Query(0,ge=0)):
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        rows=db.execute("select seq,id,payload from spatial_brain.events where device=%s and seq>%s order by seq limit 100",
                        (device,after)).fetchall()
    return {"events":[{"cursor":s,"event_id":i,**p} for s,i,p in rows],"cursor":rows[-1][0] if rows else after}


def authorized(request: Request):
    principal=authenticate(request, "spatial:write" if request.method=="POST" else "spatial:read")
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
