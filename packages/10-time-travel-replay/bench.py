"""Run a real gateway credit, fail at step four, fork and prove earlier calls reused."""
import json
import os
from pathlib import Path
import time
from uuid import uuid4
from adapter import BillingAdapter, mint
from engine import advance, create, details, events, fork, connection

root=Path(__file__).resolve().parents[2]
if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"postgresql://replay:{os.environ['REPLAY_PASSWORD']}@postgres:5432/platform"
    os.environ["GATEWAY_URL"] = "http://billing:8000/mcp"
tenant=str(uuid4())
adapter=BillingAdapter()
human=mint(tenant,"human-reviewer",["billing:approve"])
started=time.perf_counter()
first=create(tenant,"replay-demo",2500,"SLA","inject_failure")
trace=[advance(first,adapter),advance(first,adapter,human),advance(first,adapter),advance(first,adapter)]
assert [item["step"] for item in trace]==[1,2,3,4] and trace[-1]["state"]=="failed"
branch=fork(first,3,"revised_policy")
trace.extend(advance(branch,adapter) for _ in range(3))
assert trace[-1]["state"]=="done" and adapter.calls=={1:1,2:1,3:1}
prior=events(first);branched=events(branch)
assert [item["kind"] for item in branched[:3]]==["reused"]*3
assert prior[2]["payload"]["credit_id"]==branched[2]["payload"]["credit_id"]
with connection() as db:
    count=db.execute("SELECT count(*) FROM workflow_replay.effects WHERE root_id=%s",(details(first)["root_id"],)).fetchone()[0]
assert count==3
report={"first_run":first,"fork":branch,"failure_step":4,"reused_steps":[1,2,3],
        "tool_calls":adapter.calls,"effect_rows":count,"credit_id":prior[2]["payload"]["credit_id"],
        "same_receipt":prior[2]["payload"]==branched[2]["payload"],
        "elapsed_ms":round((time.perf_counter()-started)*1000,2),"events":{"first":prior,"fork":branched}}
(root/"artifacts/replay-bench.json").write_text(json.dumps(report,indent=2)+"\n")
print("PASS failure at step 4, fork from 3, no repeated tool calls to steps 1-3")
