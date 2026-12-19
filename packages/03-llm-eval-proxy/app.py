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
class Request(BaseModel):
    messages:list[Message]=Field(min_length=1,max_length=8)
    model:Literal["local","public-free"]="local"
    max_tokens:int=Field(default=128,ge=1,le=512)

def redact(text):
    text=re.sub(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", "[EMAIL]", text)
    return re.sub(r"(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)", "[PHONE]",text)

@app.get("/health")
def health(): return {"ok":True}

@app.post("/v1/chat/completions")
async def completions(req:Request):
    public=req.model=="public-free"
    if public and os.getenv("ENABLE_PUBLIC_INFERENCE")!="true":
        raise HTTPException(403,"Public inference disabled")
    messages=[{"role":m.role,"content":redact(m.content)} for m in req.messages]
    async with httpx.AsyncClient(timeout=60) as client:
        try:
            r=await client.post(os.environ["LITELLM_URL"]+"/v1/chat/completions",
              headers={"Authorization":"Bearer "+os.environ["LITELLM_MASTER_KEY"]},
              json={"model":req.model,"messages":messages,"max_tokens":req.max_tokens})
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError:
            raise HTTPException(503,"Inference unavailable")
