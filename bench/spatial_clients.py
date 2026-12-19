"""Two headless devices replay and synchronize events over the deployed API."""
import base64
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

env = dict(line.split("=", 1) for line in Path(".env").read_text().splitlines()
           if "=" in line and not line.startswith("#"))


def token(device):
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=").decode()
    data = encode({"alg": "HS256", "typ": "JWT"}) + "." + encode({
        "sub": "device-simulator", "tenant_id": device, "roles": ["spatial:read", "spatial:write"],
        "iss": "agentic-platform-local", "aud": "mcp-billing-gateway", "exp": int(time.time()) + 300})
    signature = hmac.new(env["GATEWAY_JWT_SECRET"].encode(), data.encode(), hashlib.sha256).digest()
    return data + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


def exchange(device, bearer, method="GET", event=None, after=0):
    address = f"http://127.0.0.1:8006/devices/{device}/events?after={after}"
    body = None if event is None else json.dumps(event).encode()
    request = urllib.request.Request(address, body, {"Authorization": "Bearer " + bearer,
        "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def run_device():
    device = str(uuid4())
    bearer = token(device)
    events = [{"event_id": str(uuid4()), "text": f"marker {i}", "position": [i, 0, 0]}
              for i in range(20)]
    with ThreadPoolExecutor(max_workers=10) as pool:
        receipts = list(pool.map(lambda e: exchange(device, bearer, "POST", e), events))
        replays = list(pool.map(lambda e: exchange(device, bearer, "POST", e), events))
    assert receipts == replays
    first = exchange(device, bearer)
    cursors = [item["cursor"] for item in first["events"]]
    assert len(cursors) == 20 and cursors == sorted(set(cursors))
    assert exchange(device, bearer, after=cursors[-1])["events"] == []
    try:
        exchange(device, bearer, "POST", {**events[0], "text": "conflict"})
    except urllib.error.HTTPError as error:
        assert error.code == 409
    else:
        raise AssertionError("Conflicting replay accepted")
    return {"device": device, "events": len(cursors), "cursor": cursors[-1], "replay_count": len(replays)}


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        report = list(pool.map(lambda _: run_device(), range(2)))
    Path("artifacts/spatial-client-sync.json").write_text(json.dumps(report, indent=2) + "\n")
    print("PASS two devices synchronized 40 events with repeat and conflict checks")
