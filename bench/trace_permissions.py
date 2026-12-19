"""Run inside evaluation container to prove the dedicated DB role cannot read billing."""
import os
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute("SELECT count(*) FROM feedback_eval.traces").fetchone()
    try:
        conn.execute("SELECT count(*) FROM billing.ledger").fetchone()
    except psycopg.errors.InsufficientPrivilege:
        conn.rollback()
    else:
        raise AssertionError("Evaluation role unexpectedly read billing ledger")
print("PASS: evaluation role can read traces and cannot read billing ledger")
