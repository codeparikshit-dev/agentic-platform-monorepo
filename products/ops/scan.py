import json
import os
import subprocess
from pathlib import Path
scanner=os.environ.get('TRIVY_BIN','/home/ubuntu/portfolio-smoke-y2jmzV/trivy')
report=Path.home()/'agentic-platform-scans'/'product-studio.json'
report.parent.mkdir(mode=0o700,exist_ok=True)
subprocess.run([scanner,'image','--image-src','docker','--scanners','vuln','--severity','HIGH,CRITICAL','--format','json','--output',str(report),'agentic-product-studio:local'],check=True)
data=json.loads(report.read_text())
image=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}','agentic-product-studio:local'],text=True).strip()
if data['Metadata']['ImageID']!=image or not data.get('Results'): raise SystemExit('Incomplete image evidence')
findings=[v for r in data['Results'] for v in r.get('Vulnerabilities',[])]
critical=sum(v['Severity']=='CRITICAL' for v in findings)
fixable=sum(bool(v.get('FixedVersion')) for v in findings)
print(json.dumps({'high':sum(v['Severity']=='HIGH' for v in findings),'critical':critical,'fixable':fixable}))
if critical or fixable: raise SystemExit('Image release gate failed')
