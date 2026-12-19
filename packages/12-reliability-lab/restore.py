"""Restore a synthetic schema dump into a disposable, network-isolated PostgreSQL."""
import argparse
import json
from pathlib import Path
import secrets
import subprocess
import time


def run(args, data=None):
    result=subprocess.run(args,input=data,capture_output=True,check=False)
    if result.returncode:
        raise RuntimeError(f"Command failed: {args[:3]}: {result.stderr[-400:].decode(errors='replace')}")
    return result.stdout


def count(args):
    return int(run(args).strip())


FINGERPRINT="SELECT md5(coalesce(string_agg(case_id::text || ':' || input_hash || ':' || model_version, ',' ORDER BY case_id),'')) FROM feedback_eval.cases"


def drill(project):
    source=["docker","compose","-p",project,"exec","-T","postgres"]
    source_count=count(source+["psql","-U","postgres","-d","platform","-Atc",
        "SELECT count(*) FROM feedback_eval.cases"])
    source_fingerprint=run(source+["psql","-U","postgres","-d","platform","-Atc",FINGERPRINT]).strip().decode()
    started=time.perf_counter()
    dump=run(source+["pg_dump","--no-owner","--no-privileges","-U","postgres","-n","feedback_eval","platform"])
    container="restore-drill-"+secrets.token_hex(5)
    password=secrets.token_hex(24)
    run(["docker","run","-d","--rm","--name",container,"--network","none",
         "--memory","512m","--cpus","1","--tmpfs","/var/lib/postgresql/data:rw,size=512m",
         "-e","POSTGRES_PASSWORD="+password,"postgres:16"])
    try:
        for _ in range(60):
            ready=subprocess.run(["docker","exec",container,"pg_isready","-U","postgres"],capture_output=True)
            if ready.returncode==0:
                break
            time.sleep(.5)
        else:
            raise RuntimeError("Disposable Postgres did not become ready")
        run(["docker","exec","-i",container,"psql","-v","ON_ERROR_STOP=1","-U","postgres","-d","postgres"],dump)
        restored=count(["docker","exec",container,"psql","-U","postgres","-d","postgres","-Atc",
            "SELECT count(*) FROM feedback_eval.cases"])
        restored_fingerprint=run(["docker","exec",container,"psql","-U","postgres","-d","postgres","-Atc",FINGERPRINT]).strip().decode()
        if restored!=source_count or restored_fingerprint!=source_fingerprint:
            raise AssertionError("Restore count or fingerprint mismatch")
        return {"environment":"network-isolated disposable postgres:16 container",
            "schema":"feedback_eval","source_cases":source_count,"restored_cases":restored,
            "source_fingerprint":source_fingerprint,"restored_fingerprint":restored_fingerprint,
            "restore_verified":True,"elapsed_ms":round((time.perf_counter()-started)*1000,2),
            "scope":"synthetic evaluation schema only"}
    finally:
        subprocess.run(["docker","stop",container],capture_output=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--project",default="agentic-platform")
    p.add_argument("--output",default="artifacts/restore-drill.json")
    args=p.parse_args()
    result=drill(args.project)
    path=Path(args.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
