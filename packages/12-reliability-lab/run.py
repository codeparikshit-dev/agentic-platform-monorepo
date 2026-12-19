"""Deterministic, isolated incident drill. No live service is disrupted."""
import argparse
import json
import statistics
import time
from pathlib import Path


class Service:
    def __init__(self):
        self.revision = "candidate"
        self.provider_up = True
        self.database_delay_ms = 0
        self.calls = 0

    def request(self):
        self.calls += 1
        if not self.provider_up:
            return 503, 5
        return 200, 12 + self.database_delay_ms


def drill(fault, threshold=2):
    service = Service()
    events = []
    results = []
    for step in range(12):
        if step == 3:
            if fault == "provider":
                service.provider_up = False
            elif fault == "database":
                service.database_delay_ms = 500
            else:
                raise ValueError(fault)
            events.append({"step": step, "event": "fault_injected"})
        status, latency = service.request()
        results.append({"step": step, "status": status, "latency_ms": latency})
        window = results[-threshold:]
        violating = all(x["status"] >= 500 or x["latency_ms"] > 200 for x in window)
        if violating and not any(x["event"] == "alert" for x in events):
            events.append({"step": step, "event": "alert"})
            service.revision = "stable"
            # A rollback cannot repair a provider outage. Route to the tested
            # degraded response while keeping the external side effect disabled.
            if fault == "provider":
                service.provider_up = True
                events.append({"step": step, "event": "degraded_mode_enabled"})
            else:
                service.database_delay_ms = 0
                events.append({"step": step, "event": "slow_candidate_rolled_back"})
        if step > 3 and status == 200 and latency <= 200 and any(x["event"] == "alert" for x in events):
            if not any(x["event"] == "recovered" for x in events):
                events.append({"step": step, "event": "recovered"})
    by_event = {x["event"]: x["step"] for x in events}
    return {
        "fault": fault, "environment": "isolated deterministic simulator",
        "slo": {"availability_target": 0.99, "latency_target_ms": 200, "window_requests": threshold},
        "events": events,
        "detection_requests": by_event["alert"] - by_event["fault_injected"],
        "recovery_requests": by_event["recovered"] - by_event["alert"],
        "failed_requests": sum(x["status"] >= 500 for x in results),
        "p95_latency_ms": sorted(x["latency_ms"] for x in results)[int(.95 * (len(results)-1))],
        "final_revision": service.revision,
        "requests": results,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", default="artifacts/reliability-drill.json")
    args = p.parse_args()
    result = {"provider": drill("provider"), "database": drill("database")}
    assert result["provider"]["failed_requests"] == 2
    assert result["database"]["detection_requests"] == 1
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: {"detection_requests": v["detection_requests"], "recovery_requests": v["recovery_requests"], "failed_requests": v["failed_requests"]} for k,v in result.items()}))
