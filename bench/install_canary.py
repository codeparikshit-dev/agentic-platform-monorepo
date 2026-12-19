"""Install a preview-only billing role on an existing Compose PostgreSQL volume."""
import argparse
from pathlib import Path
import secrets
import subprocess

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--project",default="agentic-platform")
args=parser.parse_args()
env=root/".env"
if not env.exists():
    raise SystemExit("Run bootstrap.py first")
values=dict(line.split("=",1) for line in env.read_text().splitlines() if "=" in line and not line.startswith("#"))
password=values.get("BILLING_CANARY_PASSWORD")
if not password:
    password=secrets.token_hex(24)
    with env.open("a") as stream:stream.write("BILLING_CANARY_PASSWORD="+password+"\n")
env.chmod(0o600)
if any(c not in "0123456789abcdef" for c in password):
    raise SystemExit("Expected generated hex password")
sql=f"""DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='billing_canary') THEN
   CREATE ROLE billing_canary LOGIN PASSWORD '{password}';
 ELSE
   ALTER ROLE billing_canary PASSWORD '{password}';
 END IF;
 END $$;
 REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA billing FROM PUBLIC;
 GRANT USAGE ON SCHEMA billing TO billing_canary;
 GRANT EXECUTE ON FUNCTION billing.payload_hash(uuid,text,text,bigint,text) TO billing_canary;
"""
result=subprocess.run(["docker","compose","-p",args.project,"exec","-T","postgres",
    "psql","-v","ON_ERROR_STOP=1","-U","postgres","-d","platform"],cwd=root,
    input=sql,text=True,capture_output=True)
if result.returncode:
    raise SystemExit(result.stderr[-800:])
print("Installed preview-only billing_canary role")
