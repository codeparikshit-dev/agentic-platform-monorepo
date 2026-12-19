"""Isolated HTTP fault drill. Never routes production traffic."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from urllib.error import HTTPError
from urllib.request import urlopen


class State:
    provider_up = True
    database_delay_ms = 0
    revision = "candidate"


class Handler(BaseHTTPRequestHandler):
    state = None

    def do_GET(self):
        if self.path != "/journey":
            self.send_error(404)
            return
        state = self.state
        if state.database_delay_ms:
            time.sleep(state.database_delay_ms / 1000)
        status = 200 if state.provider_up else 503
        payload = json.dumps({"revision":state.revision,"degraded":state.revision == "stable"}).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_):
        pass


def drill(fault):
    state = State()
    handler = type("DrillHandler",(Handler,),{"state":state})
    server = ThreadingHTTPServer(("127.0.0.1",0),handler)
    worker = threading.Thread(target=server.serve_forever,daemon=True)
    worker.start()
    url = f"http://127.0.0.1:{server.server_port}/journey"
    results, events = [], []
    try:
        for step in range(12):
            if step == 3:
                if fault == "provider":
                    state.provider_up = False
                elif fault == "database":
                    state.database_delay_ms = 260
                else:
                    raise ValueError(fault)
                events.append({"step":step,"event":"fault_injected"})
            start = time.perf_counter()
            try:
                with urlopen(url,timeout=2) as response:
                    status = response.status
                    response.read()
            except HTTPError as exc:
                status = exc.code
            latency = round((time.perf_counter()-start)*1000,2)
            results.append({"step":step,"status":status,"latency_ms":latency})
            window=results[-2:]
            violating=len(window)==2 and all(x["status"]>=500 or x["latency_ms"]>200 for x in window)
            if violating and not any(x["event"]=="alert" for x in events):
                events.append({"step":step,"event":"alert"})
                state.revision="stable"
                if fault=="provider":
                    state.provider_up=True
                    events.append({"step":step,"event":"degraded_mode_enabled"})
                else:
                    state.database_delay_ms=0
                    events.append({"step":step,"event":"slow_candidate_rolled_back"})
            if step>3 and status==200 and latency<=200 and any(x["event"]=="alert" for x in events):
                if not any(x["event"]=="recovered" for x in events):
                    events.append({"step":step,"event":"recovered"})
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)
    by_event={x["event"]:x["step"] for x in events}
    latencies=sorted(x["latency_ms"] for x in results)
    return {"fault":fault,"environment":"isolated loopback HTTP fault server",
        "slo":{"availability_target":0.99,"latency_target_ms":200,"alert_window_requests":2},
        "events":events,
        "detection_requests":by_event["alert"]-by_event["fault_injected"],
        "recovery_requests":by_event["recovered"]-by_event["alert"],
        "failed_requests":sum(x["status"]>=500 for x in results),
        "p95_latency_ms":latencies[int(.95*(len(latencies)-1))],
        "final_revision":state.revision,"requests":results}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",default="artifacts/reliability-drill.json")
    args=p.parse_args()
    result={"provider":drill("provider"),"database":drill("database")}
    assert result["provider"]["failed_requests"]==2
    assert result["database"]["detection_requests"]==1
    path=Path(args.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({key:{"detection_requests":v["detection_requests"],
        "recovery_requests":v["recovery_requests"],"failed_requests":v["failed_requests"]}
        for key,v in result.items()}))
