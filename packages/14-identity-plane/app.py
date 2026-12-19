"""Private demonstration issuer. Not an OAuth authorization server."""
import base64
import hmac
import os
import secrets
import time
from uuid import UUID, uuid4

import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()
ISSUER = "agentic-platform-identity-lab"
AUDIENCE = "mcp-billing-gateway"


class Issue(BaseModel):
    sub: str = Field(min_length=1, max_length=200)
    tenant_id: UUID
    roles: list[str]
    ttl_seconds: int = Field(default=180, ge=1, le=300)


class Revoke(BaseModel):
    jti: UUID


def admin(value):
    secret = os.environ.get("IDENTITY_ADMIN_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(503, "Admin secret absent")
    if not value or not hmac.compare_digest(value, secret):
        raise HTTPException(401, "Admin credential required")


def new_key(conn):
    kid = uuid4().hex
    seed = secrets.token_bytes(32)
    conn.execute("INSERT INTO identity_plane.signing_keys(kid,private_seed) VALUES(%s,%s)", (kid, seed))
    conn.execute("INSERT INTO identity_plane.audit(event_id,event_type,kid) VALUES(%s,'key_created',%s)", (uuid4(), kid))
    return kid, seed


def current_key(conn):
    conn.execute("SELECT pg_advisory_xact_lock(52122)")
    row = conn.execute("SELECT kid,private_seed FROM identity_plane.signing_keys WHERE issue_enabled ORDER BY created_at DESC LIMIT 1").fetchone()
    return row or new_key(conn)


def jwk(kid, seed):
    pub = Ed25519PrivateKey.from_private_bytes(bytes(seed)).public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return {"kty":"OKP", "crv":"Ed25519", "alg":"EdDSA", "use":"sig", "kid":kid,
            "x":base64.urlsafe_b64encode(pub).decode().rstrip("=")}


@app.get("/health")
def health():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("SELECT 1")
    return {"status":"ok"}


@app.get("/jwks")
def keys():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        rows = conn.execute("SELECT kid,private_seed FROM identity_plane.signing_keys WHERE issue_enabled OR verify_until > now()").fetchall()
    return {"keys":[jwk(*row) for row in rows]}


@app.post("/issue")
def issue(body: Issue, x_admin_secret: str | None = Header(default=None)):
    admin(x_admin_secret)
    allowed = {"billing:read","billing:issue","billing:approve"}
    if not body.roles or set(body.roles) - allowed:
        raise HTTPException(400, "Unsupported role")
    now = int(time.time())
    jti = uuid4()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        kid, seed = current_key(conn)
        conn.execute("INSERT INTO identity_plane.audit(event_id,event_type,subject,tenant_id,kid) VALUES(%s,'issued',%s,%s,%s)",
                     (uuid4(), body.sub, body.tenant_id, kid))
    token = jwt.encode({"sub":body.sub,"tenant_id":str(body.tenant_id),"roles":body.roles,
        "iss":ISSUER,"aud":AUDIENCE,"iat":now,"exp":now+body.ttl_seconds,"jti":str(jti)},
        Ed25519PrivateKey.from_private_bytes(bytes(seed)),algorithm="EdDSA",headers={"kid":kid})
    return {"access_token":token,"token_type":"Bearer","expires_in":body.ttl_seconds,"jti":str(jti)}


@app.post("/rotate")
def rotate(x_admin_secret: str | None = Header(default=None)):
    admin(x_admin_secret)
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(52122)")
        conn.execute("UPDATE identity_plane.signing_keys SET issue_enabled=false, verify_until=now()+interval '5 minutes' WHERE issue_enabled")
        kid, _ = new_key(conn)
    return {"kid":kid,"overlap_seconds":300}


@app.post("/revoke")
def revoke(body: Revoke, x_admin_secret: str | None = Header(default=None)):
    admin(x_admin_secret)
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("INSERT INTO identity_plane.revoked(jti) VALUES(%s) ON CONFLICT DO NOTHING", (body.jti,))
        conn.execute("INSERT INTO identity_plane.audit(event_id,event_type,subject) VALUES(%s,'revoked',%s)", (uuid4(), str(body.jti)))
    return {"revoked":True}


@app.get("/active/{jti}")
def active(jti: UUID):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        revoked = conn.execute("SELECT 1 FROM identity_plane.revoked WHERE jti=%s", (jti,)).fetchone()
    return {"active":not bool(revoked)}


class Verify(BaseModel):
    exchange: str | None = None


@app.post("/verify")
def verify_access(body: Verify, authorization: str = Header(default=""), x_delegation_key: str = Header(default="")):
    """Private resource servers delegate verification. Never accept caller-selected scopes."""
    secret = os.environ.get("GATEWAY_JWT_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(503, "Verifier disabled")
    scheme, _, token = authorization.partition(" ")
    try:
        if scheme.lower() != "bearer":
            raise ValueError()
        claims = jwt.decode(token, secret, algorithms=["HS256"], audience=AUDIENCE,
            issuer="agentic-platform-local",
            options={"require":["exp","sub","tenant_id","roles","iss","aud"]})
        if not all(isinstance(claims[k], str) and claims[k] for k in ("sub","tenant_id")):
            raise ValueError()
        if not isinstance(claims["roles"], list) or not all(isinstance(x,str) for x in claims["roles"]):
            raise ValueError()
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(401, "Invalid token") from None
    if body.exchange is None:
        return {key:claims[key] for key in ("sub","tenant_id","roles")}
    if body.exchange not in ("revenue","replay") or body.exchange+":operate" not in claims["roles"]:
        raise HTTPException(403, "Invalid delegation")
    expected = os.getenv(body.exchange.upper()+"_DELEGATION_KEY","")
    if len(expected)<32 or not hmac.compare_digest(expected,x_delegation_key):
        raise HTTPException(403, "Service credential required")
    now = int(time.time())
    delegated = dict(sub=body.exchange+"-service",tenant_id=claims["tenant_id"],
        roles=["billing:read","billing:issue"],iss="agentic-platform-local",aud=AUDIENCE,
        exp=min(now+30,int(claims["exp"])),iat=now,jti=str(uuid4()))
    return {"access_token":jwt.encode(delegated, secret, algorithm="HS256")}
