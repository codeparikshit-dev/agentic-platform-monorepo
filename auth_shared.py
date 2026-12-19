import os
import time
from collections import OrderedDict
from threading import Lock
from dataclasses import dataclass
from uuid import UUID
import jwt
import httpx
from fastapi import HTTPException, Request

@dataclass(frozen=True)
class Principal:
    sub: str
    tenant_id: str
    roles: frozenset[str]

def authenticate(request: Request, role: str) -> Principal:
    identity_url = os.environ.get("IDENTITY_URL", "")
    secret = os.environ.get("GATEWAY_JWT_SECRET", "")
    verifier = os.getenv("VERIFY_URL")
    if not verifier and not identity_url and len(secret) < 32:
        raise HTTPException(503, "Authentication is not configured")
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Bearer token required")
    try:
        if verifier:
            response = httpx.post(verifier, json={}, headers={"Authorization":"Bearer "+token},
                                  timeout=4, trust_env=False)
            if response.status_code != 200:
                raise ValueError("Verification failed")
            claims = response.json()
        elif identity_url:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "EdDSA" or not header.get("kid"):
                raise ValueError("Unsupported signing header")
            with httpx.Client(timeout=2) as client:
                jwks = client.get(identity_url + "/jwks").raise_for_status().json()
                matching = [x for x in jwks["keys"] if x.get("kid") == header["kid"] and x.get("alg") == "EdDSA"]
                if len(matching) != 1:
                    raise ValueError("Unknown key")
                public_key = jwt.PyJWK.from_dict(matching[0]).key
                claims = jwt.decode(token, public_key, algorithms=["EdDSA"],
                    audience="mcp-billing-gateway", issuer="agentic-platform-identity-lab",
                    options={"require":["sub","tenant_id","exp","aud","iss","roles","jti"]})
                UUID(claims["jti"])
                state = client.get(identity_url + "/active/" + claims["jti"]).raise_for_status().json()
                if state.get("active") is not True:
                    raise ValueError("Revoked token")
        else:
            claims = jwt.decode(token, secret, algorithms=["HS256"],
                audience=os.getenv("GATEWAY_JWT_AUD","mcp-billing-gateway"),
                issuer=os.getenv("GATEWAY_JWT_ISS","agentic-platform-local"),
                options={"require":["sub","tenant_id","exp","aud","iss","roles"]})
        if not isinstance(claims["sub"],str) or not claims["sub"] or not isinstance(claims["tenant_id"],str):
            raise ValueError("Invalid identity")
        if not isinstance(claims["roles"],list) or not all(isinstance(x,str) for x in claims["roles"]):
            raise ValueError("Invalid roles")
        principal = Principal(claims["sub"],claims["tenant_id"],frozenset(claims["roles"]))
    except (jwt.PyJWTError, ValueError, TypeError, KeyError, httpx.HTTPError):
        raise HTTPException(401, "Invalid bearer token") from None
    if role not in principal.roles:
        raise HTTPException(403, "Insufficient scope")
    return principal


# Per-process token bucket. Set a shared limiter when running multiple replicas.
_buckets = OrderedDict()
_lock = Lock()

def limit(principal: Principal, route: str):
    key = (principal.tenant_id, principal.sub, route)
    now = time.monotonic()
    with _lock:
        tokens, last = _buckets.pop(key, (60.0, now))
        tokens = min(60.0, tokens + (now-last))
        allowed = tokens >= 1
        _buckets[key] = (tokens-1 if allowed else tokens, now)
        if len(_buckets) > 10000:
            _buckets.popitem(last=False)
    if not allowed:
        raise HTTPException(429, "Rate limit exceeded", headers={"Retry-After":"1"})
