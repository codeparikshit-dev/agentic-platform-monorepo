"""Scan the actual running portfolio image IDs, including infrastructure."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import argparse

p=argparse.ArgumentParser()
p.add_argument('--trivy',required=True)
p.add_argument('--output',default='artifacts/production-image-scan.json')
a=p.parse_args()
ids=subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.project=portfolio-smoke-y2jmzv'],text=True).split()
containers=json.loads(subprocess.check_output(['docker','inspect',*ids]))
cache=Path('/home/ubuntu/agentic-platform-scans');cache.mkdir(mode=0o700,exist_ok=True)
result={'checked_at':datetime.now(timezone.utc).isoformat(),'images':{}}
for c in containers:
    image=c['Image']
    if image not in result['images']:
        path=cache/(image.replace(':','-')+'.json')
        tag=c['Config']['Image']
        actual=subprocess.run(['docker','image','inspect','--format','{{.Id}}',tag],capture_output=True,text=True)
        if actual.stdout.strip()!=image:
            result['images'][image]={'services':[c['Name']],'error':'running ID unavailable under original tag'}
            continue

        subprocess.run([a.trivy,'image','--image-src','docker','--scanners','vuln','--severity','HIGH,CRITICAL','--format','json','--output',str(path),tag],check=True,stdout=subprocess.DEVNULL,stderr=None)
        data=json.loads(path.read_text())
        findings=[v for r in data.get('Results',[]) for v in r.get('Vulnerabilities',[]) or []]
        result['images'][image]={'services':[],'high':sum(v['Severity']=='HIGH' for v in findings),'critical':sum(v['Severity']=='CRITICAL' for v in findings),'fixable':sum(bool(v.get('FixedVersion')) for v in findings),'findings':[{'id':v['VulnerabilityID'],'package':v['PkgName'],'installed':v['InstalledVersion'],'fixed':v.get('FixedVersion'),'severity':v['Severity']} for v in findings]}
        print('scanned',image,flush=True)
    result['images'][image]['services'].append(c['Name'].lstrip('/'))
path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True)
path.write_text(json.dumps(result,indent=2)+'\n')
print('wrote',path)
