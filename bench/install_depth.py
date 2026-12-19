"""Idempotent schema/role setup for an existing Compose PostgreSQL volume."""
import argparse
from pathlib import Path
import secrets
import subprocess

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--project", default="agentic-platform")
args = parser.parse_args()
env = root / ".env"
if not env.exists():
    raise SystemExit("Run bootstrap.py first")
values = dict(line.split("=",1) for line in env.read_text().splitlines() if "=" in line and not line.startswith("#"))
for name in ("IDENTITY_PASSWORD","EVALUATION_PASSWORD","IDENTITY_ADMIN_SECRET"):
    if not values.get(name):
        values[name] = secrets.token_hex(32)
        with env.open("a") as out:
            out.write(f"{name}={values[name]}\n")
env.chmod(0o600)
for role, schema, filename in (("identity","identity_plane","009_identity.sql"),
                                ("evaluation","feedback_eval","010_feedback.sql")):
    password = values[role.upper()+"_PASSWORD"]
    if any(c not in "0123456789abcdef" for c in password):
        raise SystemExit("Expected generated hex password")
    sql = (root/"infra/postgres/init"/filename).read_text()
    sql += f"\nDO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN CREATE ROLE {role} LOGIN PASSWORD '{password}'; ELSE ALTER ROLE {role} PASSWORD '{password}'; END IF; END $$;\n"
    sql += f"GRANT USAGE ON SCHEMA {schema} TO {role};\nGRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA {schema} TO {role};\n"
    run = subprocess.run(["docker","compose","-p",args.project,"exec","-T","postgres","psql","-v","ON_ERROR_STOP=1","-U","postgres","-d","platform"],
                         cwd=root,input=sql,text=True,capture_output=True)
    if run.returncode:
        raise SystemExit(f"Could not install {role}: {run.stderr[-600:]}")
    print("Installed",role)
