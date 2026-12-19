"""Run a public GitHub checkout or local repository in a disposable container."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlparse

parser = argparse.ArgumentParser()
parser.add_argument("repository", help="Local path or public HTTPS GitHub URL")
parser.add_argument("--artifact", default="artifacts/qa-run.json")
args = parser.parse_args()
source = urlparse(args.repository)
checkout = Path(args.repository).resolve() if not source.scheme else None
if checkout:
    if not checkout.is_dir():
        parser.error("Local repository directory does not exist")
else:
    if source.scheme != "https" or source.hostname != "github.com" or source.username or source.password:
        parser.error("Public URLs must be HTTPS GitHub repositories")
    if len([x for x in source.path.split("/") if x]) != 2:
        parser.error("Expected an owner/repository URL")

with tempfile.TemporaryDirectory(prefix="qa-checkout-") as directory:
    if checkout:
        target = checkout
    else:
        target = Path(directory) / "repo"
        subprocess.run(["git", "clone", "--depth", "1", "--", args.repository, str(target)],
                       check=True, timeout=90, capture_output=True)
    revision = subprocess.run(["git", "-C", str(target), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10)
    commit = revision.stdout.strip() if revision.returncode == 0 else None
    image = "agentic-qa-pytest:local"
    subprocess.run(["docker", "build", "-q", "-f", str(Path(__file__).with_name("runner.Dockerfile")),
                    "-t", image, str(target)], check=True, timeout=180, capture_output=True)
    command = ["docker", "run", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges", "--pids-limit", "64", "--memory", "512m",
               "--cpus", "1", "--user", f"{os.getuid()}:{os.getgid()}", "--tmpfs", "/tmp:rw,nosuid,nodev,size=64m",
               "--mount", f"type=bind,source={target},target=/repo,readonly", image]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=120)
        report = {"passed": result.returncode == 0, "exit_code": result.returncode,
                  "stdout": result.stdout[-8000:], "stderr": result.stderr[-2000:]}
    except subprocess.TimeoutExpired:
        report = {"passed": False, "exit_code": None, "error": "timeout after 120 seconds"}
    report.update({"source": checkout.name if checkout else args.repository, "commit": commit,
                   "policy": {"network": "none", "read_only": True, "memory_mb": 512, "cpus": 1},
                   "image": image})
    content = json.dumps(report, indent=2) + "\n"
    output = Path(args.artifact)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content)
    print(content)
    raise SystemExit(0 if report["passed"] else 1)

