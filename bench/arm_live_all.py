"""Replay the private Oracle ARM checks and write one result index.

Run from the repository root with a Python environment containing websockets:
    python bench/arm_live_all.py
The audio check also needs the private Omni Kokoro container and ffmpeg.
"""
import json
from pathlib import Path
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[1]
checks = [
    ("authenticated_workflow", [sys.executable, "bench/secure_smoke.py"], None),
    ("json_schema", [sys.executable, "bench/json_schema_eval.py"], "json-schema-eval.json"),
    ("local_fallback", [sys.executable, "bench/fallback_smoke.py"], "local-fallback.json"),
    ("spatial_clients", [sys.executable, "bench/spatial_clients.py"], "spatial-client-sync.json"),
    ("public_repo_qa", [sys.executable, "packages/05-sandbox-qa-agent/run_repo.py",
        "https://github.com/codeparikshit-dev/agentic-platform-monorepo",
        "--artifact", "artifacts/qa-public-run.json"], "qa-public-run.json"),
    ("audio_triage", [sys.executable, "bench/voice_demo.py"], "voice-demo.json"),
]
results = {}
for name, command, artifact in checks:
    started = time.perf_counter()
    try:
        proc = subprocess.run(command, cwd=root, text=True, capture_output=True, timeout=180)
        results[name] = {"passed": proc.returncode == 0,
                         "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                         "artifact": artifact,
                         "output_tail": (proc.stdout + proc.stderr)[-700:]}
    except subprocess.TimeoutExpired:
        results[name] = {"passed": False, "artifact": artifact, "error": "timeout after 180 seconds"}
    print(name, "PASS" if results[name]["passed"] else "FAIL", flush=True)
report = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
          "environment": "Oracle ARM private Compose deployment", "checks": results,
          "passed": sum(item["passed"] for item in results.values()), "total": len(results)}
path = root / "artifacts" / "arm-live-summary.json"
path.write_text(json.dumps(report, indent=2) + "\n")
print(path)
raise SystemExit(0 if report["passed"] == report["total"] else 1)
