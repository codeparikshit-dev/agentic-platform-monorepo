#!/usr/bin/env python3
import datetime,json,os,subprocess
from pathlib import Path
services={}
for name in ("billing","revenue","proxy","triage","qa","spatial"):
    result=subprocess.run(["docker","inspect","--format","{{.State.Health.Status}}","portfolio-smoke-y2jmzv-"+name+"-1"],capture_output=True,text=True,timeout=8)
    services[name]="Healthy" if result.returncode==0 and result.stdout.strip()=="healthy" else "Unavailable"
out=Path("/opt/omni-stack/media/published/portfolio/status.json")
tmp=out.with_suffix(".tmp")
tmp.write_text(json.dumps(dict(checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),services=services)))
os.replace(tmp,out)
