"""Run on the private host from the release root. Uses a synthetic workflow."""
import concurrent.futures
import json
import math
import statistics
import time
from pathlib import Path

# Reuse the authenticated end-to-end smoke and its synthetic operator.
import runpy
ctx = runpy.run_path("bench/secure_smoke.py")
post, token, job = (ctx[k] for k in ("post", "token", "job"))
expected = ctx["receipt"]["credit_id"]
tenant = ctx["tenant"]
callers = [token(f"load-{i}", tenant, ["revenue:operate"]) for i in range(8)]

def worker(bearer):
    samples = []
    for i in range(30):
        start = time.perf_counter()
        reply = post(8002, "/status", job, bearer)
        if reply["credit_id"] != expected or reply["tenant"] != tenant:
            raise RuntimeError("Unexpected receipt or tenant")
        samples.append((time.perf_counter()-start)*1000)
    return samples

start = time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers=len(callers)) as executor:
    samples = sorted(t for batch in executor.map(worker, callers) for t in batch)
elapsed = time.perf_counter()-start
result = dict(route="/status", workers=len(callers), requests=len(samples),
              p50_ms=round(statistics.median(samples),2),
              p95_ms=round(samples[math.ceil(.95*len(samples))-1],2),
              duration_s=round(elapsed,2), matching_receipts=len(samples))
print(json.dumps(result))
Path("artifacts/private-load.json").write_text(json.dumps(result,indent=2)+"\n")
