"""Measure structured-output correctness of the live local model."""
import base64
import hashlib
import hmac
import json
from pathlib import Path
import time
import urllib.request
from uuid import uuid4

root = Path(__file__).resolve().parents[1]
settings = dict(line.split("=", 1) for line in (root / ".env").read_text().splitlines()
                if "=" in line and not line.startswith("#"))

def enc(value):
    return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=").decode()

unsigned = enc({"alg": "HS256", "typ": "JWT"}) + "." + enc({
    "sub": "schema-eval", "tenant_id": str(uuid4()), "roles": ["inference:use"],
    "iss": "agentic-platform-local", "aud": "mcp-billing-gateway", "exp": int(time.time()) + 300})
token = unsigned + "." + base64.urlsafe_b64encode(hmac.new(
    settings["GATEWAY_JWT_SECRET"].encode(), unsigned.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()

labels = ["READY", "ACCEPT", "DENY", "REVIEW", "RETRY", "STOP", "START", "APPROVED", "PENDING", "DONE"]
traces = []
for label in labels:
    body = {"model": "local", "max_tokens": 48, "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content":
                f'Return a JSON object with exactly one key, "label", whose value is "{label}". No other text.'}]}
    request = urllib.request.Request("http://127.0.0.1:8003/v1/chat/completions", json.dumps(body).encode(),
        {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            output = json.load(response)["choices"][0]["message"]["content"]
        try:
            parsed = json.loads(output)
            schema_valid = isinstance(parsed, dict) and set(parsed) == {"label"} and isinstance(parsed["label"], str)
            exact_match = schema_valid and parsed["label"] == label
        except json.JSONDecodeError:
            schema_valid = exact_match = False
        traces.append({"expected": label, "output": output, "schema_valid": schema_valid,
                       "exact_match": exact_match, "latency_ms": round((time.perf_counter() - started) * 1000, 2)})
    except Exception as exc:
        traces.append({"expected": label, "error": type(exc).__name__, "schema_valid": False,
                       "exact_match": False, "latency_ms": round((time.perf_counter() - started) * 1000, 2)})
artifact = {"date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "trials": traces,
            "schema_valid": sum(t["schema_valid"] for t in traces),
            "exact_matches": sum(t["exact_match"] for t in traces),
            "p95_ms": sorted(t["latency_ms"] for t in traces)[9], "paid_api_calls": 0}
(root / "artifacts" / "json-schema-eval.json").write_text(json.dumps(artifact, indent=2) + "\n")
print(json.dumps({k: v for k, v in artifact.items() if k != "trials"}))
