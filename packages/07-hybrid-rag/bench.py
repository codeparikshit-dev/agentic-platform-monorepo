"""Index 60 documents and compare dense-only retrieval to hybrid reranking."""
import json
from pathlib import Path
import statistics
import time
from rag import HybridRag, load

root = Path(__file__).resolve().parent
docs = load(root / "data/corpus.jsonl")
golden = load(root / "data/golden.jsonl")
engine = HybridRag(docs)
index = engine.index()
unsupported = engine.answer("For billing case BR-999, who owns the disputed credit?", True)
assert unsupported["abstained"] and unsupported["answer"] is None and unsupported["citations"] == []
results = {}
for name, rerank in [("dense_only", False), ("hybrid_reranked", True)]:
    trials = []
    for item in golden:
        started = time.perf_counter()
        output = engine.answer(item["query"], rerank)
        elapsed = (time.perf_counter() - started) * 1000
        cited = output["citations"]
        grounded = bool(cited) and all(docs[[d["id"] for d in docs].index(c["source_id"])]["text"][c["start"]:c["end"]] == c["quote"] for c in cited)
        trials.append({"source_id": item["source_id"], "retrieved": item["source_id"] in output["hits"],
                       "correct": output["answer"] == item["answer_span"], "grounded": grounded,
                       "abstained": output["abstained"], "latency_ms": round(elapsed, 2)})
    latencies = sorted(t["latency_ms"] for t in trials)
    results[name] = {"context_recall_at_3": sum(t["retrieved"] for t in trials) / len(trials),
                     "answer_accuracy": sum(t["correct"] for t in trials) / len(trials),
                     "faithfulness_when_answered": (sum(t["grounded"] for t in trials) / max(1, sum(not t["abstained"] for t in trials))),
                     "p50_ms": statistics.median(latencies), "p95_ms": latencies[47], "trials": trials}
report = {"corpus": "60 disclosed synthetic billing notes with legacy conflicts and OCR noise",
          "golden_questions": len(golden), "unsupported_case_abstained": True,
          "index": index, "models": {"embedding": "all-minilm"},
          "api_usd": 0, "results": results}
artifact = root.parents[1] / "artifacts/rag-bench.json"
artifact.write_text(json.dumps(report, indent=2) + "\n")
print({name: {key: value for key, value in row.items() if key != "trials"} for name, row in results.items()})
