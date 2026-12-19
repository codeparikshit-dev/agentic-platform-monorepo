"""Install optional firewall/replay schemas and roles into an existing Compose volume."""
import argparse
import os
from pathlib import Path
import secrets
import subprocess

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--project",default="agentic-platform",help="Existing Compose project name")
args=parser.parse_args()
env_path=root/".env"
if not env_path.exists(): raise SystemExit("Run python bootstrap.py first")
lines=env_path.read_text().splitlines()
values=dict(line.split("=",1) for line in lines if "=" in line and not line.startswith("#"))
for key in ("FIREWALL_PASSWORD","REPLAY_PASSWORD"):
    if not values.get(key):
        values[key]=secrets.token_hex(24)
        with env_path.open("a") as stream:stream.write(f"\n{key}={values[key]}\n")
if os.name!="nt": env_path.chmod(0o600)
for role,package,schema_name in [("firewall","08-tool-firewall","tool_firewall"),
                                 ("replay","10-time-travel-replay","workflow_replay")]:
    password=values[role.upper()+"_PASSWORD"]
    if not password or any(char not in "0123456789abcdef" for char in password):
        raise SystemExit(f"{role.upper()}_PASSWORD must be a generated hex secret")
    schema=(root/"packages"/package/"schema.sql").read_text()
    grants=f"GRANT USAGE ON SCHEMA {schema_name} TO {role};\nGRANT SELECT,INSERT ON ALL TABLES IN SCHEMA {schema_name} TO {role};\n"
    if role=="replay":grants+="GRANT USAGE ON ALL SEQUENCES IN SCHEMA workflow_replay TO replay;\n"
    sql=schema+f"\nDO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN CREATE ROLE {role} LOGIN PASSWORD '{password}'; ELSE ALTER ROLE {role} PASSWORD '{password}'; END IF; END $$;\n"+grants
    command=["docker","compose","-p",args.project,"exec","-T","postgres","psql","-v","ON_ERROR_STOP=1","-U","postgres","-d","platform"]
    result=subprocess.run(command,cwd=root,input=sql,text=True,capture_output=True)
    if result.returncode:
        raise SystemExit(f"Failed to install {role} schema/role; inspect PostgreSQL locally")
    print("Installed",role,"schema and dedicated role")
