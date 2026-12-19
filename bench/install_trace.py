"""Apply the trace extension to an existing Compose volume."""
import argparse
from pathlib import Path
import subprocess

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--project",default="agentic-platform")
args=parser.parse_args()
sql=(root/"infra/postgres/init/011_trace.sql").read_text()
result=subprocess.run(["docker","compose","-p",args.project,"exec","-T","postgres",
    "psql","-v","ON_ERROR_STOP=1","-U","postgres","-d","platform"],cwd=root,
    input=sql,text=True,capture_output=True)
if result.returncode:
    raise SystemExit(result.stderr[-800:])
print("Installed tenant-scoped trace tables and case linkage")
