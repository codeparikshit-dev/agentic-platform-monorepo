"""Run inside billing-canary to verify preview works but claims are forbidden."""
import os
from uuid import uuid4
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    tenant=uuid4()
    value=conn.execute("SELECT billing.payload_hash(%s,%s,%s,%s,%s)",
        (tenant,"fixture","USD",2500,"canary")).fetchone()[0]
    assert len(value)==32
    try:
        conn.execute("SELECT billing.claim(%s,%s,%s,%s)",
            (tenant,uuid4(),"fixture-key",value))
    except psycopg.errors.InsufficientPrivilege:
        conn.rollback()
    else:
        raise AssertionError("Canary role unexpectedly claimed a credit")
print("PASS: canary can compute preview hash and cannot claim a billing credit")
