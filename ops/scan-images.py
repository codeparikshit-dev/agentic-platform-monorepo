"""Scan running Compose images. Fail closed on missing or mismatched evidence."""
import argparse
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--trivy", required=True)
parser.add_argument("--output", default="artifacts/production-image-scan.json")
parser.add_argument("--project", default=os.getenv("DEPLOY_PROJECT", "portfolio-smoke-y2jmzv"))
parser.add_argument("--gate", action="store_true", help="Fail on critical or fixable high findings")
parser.add_argument("--reuse-unavailable", action="store_true",
                    help="Accept a matching scan less than 24h old only when the image tag moved")
args = parser.parse_args()
cache = Path.home() / "agentic-platform-scans"
cache.mkdir(mode=0o700, exist_ok=True)
now = datetime.now(timezone.utc)
images = {}
ids = subprocess.check_output(["docker", "ps", "-q", "--filter",
                               "label=com.docker.compose.project=" + args.project], text=True).split()
if not ids:
    raise SystemExit("No running project containers")


def scan(image, tag):
    path = cache / (image.replace(":", "-") + ".json")
    actual = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", tag],
                            capture_output=True, text=True)
    cached = actual.stdout.strip() != image
    if cached:
        if not args.reuse_unavailable or not path.is_file():
            raise ValueError("Running image unavailable under original tag")
    else:
        subprocess.run([args.trivy, "image", "--image-src", "docker", "--scanners", "vuln",
                        "--severity", "HIGH,CRITICAL", "--format", "json", "--output",
                        str(path), tag], check=True)
    data = json.loads(path.read_text())
    if data["Metadata"]["ImageID"] != image or not data.get("Results"):
        raise ValueError("Wrong image or missing scan results")
    created = datetime.fromisoformat(data["CreatedAt"].replace("Z", "+00:00"))
    if cached and not timedelta(0) <= now - created <= timedelta(hours=24):
        raise ValueError("Expired cached scan")
    findings = [v for result in data["Results"] for v in result.get("Vulnerabilities") or []]
    return dict(scanned_at=created.isoformat(), cached=cached,
                high=sum(v["Severity"] == "HIGH" for v in findings),
                critical=sum(v["Severity"] == "CRITICAL" for v in findings),
                fixable=sum(bool(v.get("FixedVersion")) for v in findings),
                findings=[dict(id=v["VulnerabilityID"], package=v["PkgName"],
                               installed=v["InstalledVersion"], fixed=v.get("FixedVersion"),
                               severity=v["Severity"]) for v in findings])


for container in json.loads(subprocess.check_output(["docker", "inspect", *ids])):
    image = container["Image"]
    if image not in images:
        try:
            images[image] = scan(image, container["Config"]["Image"])
        except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
            images[image] = {"error": str(exc)}
    images[image].setdefault("services", []).append(container["Name"].lstrip("/"))

output = Path(args.output)
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(dict(checked_at=now.isoformat(), images=images), indent=2)+"\n")
print("Images", len(images), {k: sum(v.get(k, 0) for v in images.values())
                             for k in ("high", "critical", "fixable", "cached")})
if any("error" in v for v in images.values()):
    raise SystemExit("Incomplete scan. Inspect the errors in the report.")
if args.gate and any(v["critical"] or v["fixable"] for v in images.values()):
    raise SystemExit("Critical or fixable findings remain")
