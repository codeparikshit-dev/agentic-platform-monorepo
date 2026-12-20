"""Run on private ARM host. Synthetic invoice, three agents, review, credit and replay."""
import json
import runpy
from pathlib import Path
from uuid import uuid4

ctx=runpy.run_path('bench/secure_smoke.py')
post,token=ctx['post'],ctx['token']
tenant=str(uuid4())
operator=token('agent-smoke-operator',tenant,['revenue:operate','inference:use'])
reviewer=token('agent-smoke-reviewer',tenant,['billing:approve'])
job=post(8002,'/start',{'invoice':'synthetic-agent-smoke','cents':2500,'reason':'SLA','tenant':tenant},operator)
preview=post(8002,'/tick',job,operator)
assert preview['state']=='awaiting_review'
first=post(8002,'/agents/run',job,operator)
second=post(8002,'/agents/run',job,operator)
assert first['model_calls']==3 and second['model_calls']==0
assert first['agents']==second['agents'] and first['side_effects']==0
assert first['approval_required']
post(8002,'/review',{**job,'digest':preview['digest'],'accept':True},reviewer)
receipt=post(8002,'/tick',job,operator)
assert receipt['state']=='done'
assert post(8002,'/tick',job,operator)['credit_id']==receipt['credit_id']
result={'workflow_id':job['id'],'role_count':3,'first_model_calls':first['model_calls'],
        'replay_model_calls':second['model_calls'],'agent_side_effects':0,
        'approval_required':True,'receipt_replayed':True,'scope':'synthetic private ARM workflow; local model'}
Path('artifacts/agents-arm-smoke.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
