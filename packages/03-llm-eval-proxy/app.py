from auth_shared import authenticate, limit
from fastapi import Request, Depends, HTTPException
import os
import re
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

app=FastAPI()
class Message(BaseModel):
    role:Literal["user","system","assistant"]
    content:str=Field(max_length=8000)
class ResponseFormat(BaseModel):
    type:Literal["json_object"]
class Request(BaseModel):
    messages:list[Message]=Field(min_length=1,max_length=8)
    model:Literal["local","fallback-demo","public-free"]="local"
    max_tokens:int=Field(default=128,ge=1,le=512)
    response_format:ResponseFormat|None=None

def redact(text):
    text=re.sub(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", "[EMAIL]", text)
    return re.sub(r"(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)", "[PHONE]",text)

@app.get("/health")
def health(): return {"ok":True}

@app.post("/v1/chat/completions")
async def completions(req:Request):
    if os.getenv("SRE_FAULT_MODE") == "inference-503":
        raise HTTPException(503,"Canary inference fault")
    public=req.model=="public-free"
    if public and os.getenv("ENABLE_PUBLIC_INFERENCE")!="true":
        raise HTTPException(403,"Public inference disabled")
    messages=[{"role":m.role,"content":redact(m.content)} for m in req.messages]
    async with httpx.AsyncClient(timeout=60) as client:
        try:
            payload={"model":req.model,"messages":messages,"max_tokens":req.max_tokens}
            if req.response_format is not None:
                payload["response_format"]=req.response_format.model_dump()
            r=await client.post(os.environ["LITELLM_URL"]+"/v1/chat/completions",
              headers={"Authorization":"Bearer "+os.environ["LITELLM_MASTER_KEY"]},
              json=payload)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError:
            raise HTTPException(503,"Inference unavailable")


def authorized(request: Request):
    principal=authenticate(request, "inference:use")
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
