"""Real disposable kind-cluster checks; never changes the Compose billing service."""
import argparse
import json
from pathlib import Path
import statistics
import subprocess
import time
import urllib.request


def command(kubectl,*args,input_data=None,check=True):
    result=subprocess.run([kubectl,"--context","kind-agentlab","-n","agentlab",*args],
                          input=input_data,text=True,capture_output=True)
    if check and result.returncode:
        raise RuntimeError(result.stderr[-500:])
    return result


def obj(kubectl,kind,name):
    result=command(kubectl,"get",kind,name,"-o","json",check=False)
    return json.loads(result.stdout) if result.returncode==0 else None


def until(kubectl,predicate,timeout=40):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():return round((time.monotonic()-(deadline-timeout))*1000,2)
        time.sleep(.25)
    raise TimeoutError("Controller did not reach expected state")


def patch(kubectl,kind,name,value):
    return command(kubectl,"patch",kind,name,"--type=merge","-p",json.dumps(value))


def run(kubectl):
    until(kubectl,lambda:(obj(kubectl,"aw","agent-demo") or {}).get("status",{}).get("phase")=="Ready")
    stable_before=urllib.request.urlopen("http://127.0.0.1:8001/health",timeout=3).status
    patch(kubectl,"deployment","agent-demo",{"spec":{"replicas":2}})
    drift_ms=until(kubectl,lambda:(obj(kubectl,"deployment","agent-demo") or {}).get("spec",{}).get("replicas")==1)
    command(kubectl,"delete","deployment","agent-demo","--wait=false")
    recreated_ms=until(kubectl,lambda:(obj(kubectl,"deployment","agent-demo") or {}).get("status",{}).get("readyReplicas")==1,90)
    patch(kubectl,"aw","agent-demo",{"spec":{"tenant":"wrong-tenant"}})
    reject_ms=until(kubectl,lambda:(obj(kubectl,"aw","agent-demo") or {}).get("status",{}).get("phase")=="Rejected" and obj(kubectl,"deployment","agent-demo") is None)
    patch(kubectl,"aw","agent-demo",{"spec":{"tenant":"tenant-demo"}})
    restore_ms=until(kubectl,lambda:(obj(kubectl,"aw","agent-demo") or {}).get("status",{}).get("phase")=="Ready",90)
    quota=command(kubectl,"patch","aw","agent-demo","--type=merge","-p",'{"spec":{"replicas":4}}',check=False)
    if quota.returncode==0:raise AssertionError("CRD accepted replicas above quota")
    trials=[]
    for n in range(12):
        replicas=2 if n%2==0 else 1
        patch(kubectl,"aw","agent-demo",{"spec":{"replicas":replicas}})
        trials.append(until(kubectl,lambda:(obj(kubectl,"deployment","agent-demo") or {}).get("spec",{}).get("replicas")==replicas,40))
    stable_after=urllib.request.urlopen("http://127.0.0.1:8001/health",timeout=3).status
    if (stable_before,stable_after)!=(200,200):raise AssertionError("Compose billing health changed")
    return {"environment":"Oracle ARM disposable kind v0.33.0 cluster; Kubernetes v1.37.0",
            "controller":"Go client-go v0.36.4","namespace":"agentlab",
            "cross_tenant_rejected_and_workload_removed":True,"replica_quota_enforced_by_crd":True,
            "deployment_drift_repair_ms":drift_ms,"deleted_deployment_recovery_ms":recreated_ms,
            "tenant_rejection_ms":reject_ms,"tenant_restore_ms":restore_ms,
            "reconcile_trials":len(trials),"reconcile_p50_ms":round(statistics.median(trials),2),
            "reconcile_p95_ms":sorted(trials)[int(.95*(len(trials)-1))],
            "stable_billing_http_before_after":[stable_before,stable_after],
            "billing_mutations_in_test":0,"claim":"private cluster lab; no production Kubernetes claim"}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--kubectl",required=True)
    p.add_argument("--output",default="artifacts/k8s-operator-smoke.json")
    a=p.parse_args()
    result=run(a.kubectl)
    path=Path(a.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
