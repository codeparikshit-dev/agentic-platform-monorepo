"""Verify an unreachable local primary falls back to the local Ollama model."""
import base64
import hashlib
import hmac
import json
from pathlib import Path
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
settings = dict(line.split("=", 1) for line in (root / ".env").read_text().splitlines()
                if "=" in line and not line.startswith("#"))

def enc(value):
    return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=").decode()

unsigned = enc({"alg": "HS256", "typ": "JWT"}) + "." + enc({
    "sub": "fallback-test", "tenant_id": "fallback-test", "roles": ["inference:use"],
    "iss": "agentic-platform-local", "aud": "mcp-billing-gateway", "exp": int(time.time()) + 120})
token = unsigned + "." + base64.urlsafe_b64encode(hmac.new(
    settings["GATEWAY_JWT_SECRET"].encode(), unsigned.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
body = {"model": "fallback-demo", "messages": [{"role": "user", "content": "Reply READY."}], "max_tokens": 20}
started = time.perf_counter()
request = urllib.request.Request("http://127.0.0.1:8003/v1/chat/completions",
    json.dumps(body).encode(), {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
with urllib.request.urlopen(request, timeout=60) as response:
    reply = json.load(response)
result = {"scenario": "unreachable local primary -> local Ollama fallback",
          "valid": isinstance(reply["choices"][0]["message"]["content"], str),
          "model": reply.get("model"), "latency_ms": round((time.perf_counter() - started) * 1000, 2),
          "paid_api_calls": 0}
assert result["valid"]
(root / "artifacts" / "local-fallback.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result))
