"""Generate a disclosed synthetic, contradictory billing runbook corpus."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
queues = ["reconciliation", "billing-review", "risk-escalation", "merchant-care", "refund-ops"]
docs, golden = [], []
for number in range(1, 61):
    case = f"BR-{number:03d}"
    queue = queues[(number * 7) % len(queues)]
    deadline = 2 + (number * 3) % 9
    span = f"Resolution for {case}: send the disputed credit to {queue} within {deadline} hours."
    body = (f"# Billing note {case}\nLegacy export (superseded): send every credit to general support.\n"
            f"OCR fragment: cred1t rev1ew / {case.lower()} / owner unclear.\n"
            f"Current signed policy, version {1 + number % 4}: {span}\n"
            f"Audit footnote: duplicate webhook rows may repeat; use the current signed policy above.")
    docs.append({"id": case, "text": body, "span": span, "tenant": "portfolio-demo"})
    if number <= 50:
        golden.append({"query": f"For billing case {case}, which team owns the disputed credit and what is its deadline?",
                       "source_id": case, "answer_span": span})
for name, rows in [("corpus.jsonl", docs), ("golden.jsonl", golden)]:
    (root / name).write_text("".join(json.dumps(row) + "\n" for row in rows))
print(f"Wrote {len(docs)} synthetic docs and {len(golden)} golden questions")
