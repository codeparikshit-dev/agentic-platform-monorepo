"""Check the rendered production Compose contract without printing any secrets."""
import json
import subprocess

command = ["docker", "compose", "-f", "docker-compose.yml", "-f", "compose.production.yml", "-f", "compose.voice-omni.yml",
           "--profile", "*", "config", "--format", "json"]
services = json.loads(subprocess.check_output(command))["services"]
apps = {"billing", "revenue", "proxy", "triage", "spatial", "qa", "firewall", "replay", "evaluation"}
signers = {name for name, spec in services.items()
           if spec.get("environment", {}).get("GATEWAY_JWT_SECRET")}
if signers != {"identity"}:
    raise RuntimeError("Unexpected token signing authority")
for name in apps | {"identity", "billing-identity", "sandbox", "postgres", "whisper",
                    "ollama", "litellm", "qdrant"}:
    service = services[name]
    if service.get("restart") != "unless-stopped":
        raise RuntimeError(f"Missing restart policy for {name}")
    if any(port.get("host_ip") != "127.0.0.1" for port in service.get("ports", [])):
        raise RuntimeError(f"Unexpected listener for {name}")
    if name in apps and service["environment"].get("VERIFY_URL") != "http://identity:8000/verify":
        raise RuntimeError(f"Missing verifier for {name}")
issuer = services["identity"]["environment"]
keys = [issuer["GATEWAY_JWT_SECRET"], issuer["IDENTITY_ADMIN_SECRET"]]
for name in ("revenue", "replay"):
    key = issuer[name.upper()+"_DELEGATION_KEY"]
    if key != services[name]["environment"]["DELEGATION_KEY"]:
        raise RuntimeError(f"Credential mismatch for {name}")
    keys.append(key)
if len(set(keys)) != len(keys) or any(len(k) < 32 for k in keys):
    raise RuntimeError("Credentials must be distinct and at least 32 characters")
print("Production Compose identity, port and restart checks passed")
