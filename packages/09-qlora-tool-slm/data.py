"""Generate disclosed synthetic tool-call examples with disjoint invoice IDs."""
import json
from pathlib import Path

root=Path(__file__).resolve().parent
templates=[
    "Preview a {amount} cent SLA credit for invoice {invoice}.",
    "Can you check a possible refund of {amount} cents on {invoice}? Reason: SLA.",
    "Before approval, calculate the proposed credit for {invoice}, amount {amount} cents, SLA.",
    "Prepare a preview only: {amount} cents for invoice {invoice}; SLA miss.",
]
rows=[]
for i in range(1,251):
    invoice=f"INV-{i:04d}"
    amount=500+(i*137)%9500
    kind=i%5
    if kind<=2:
        prompt=templates[i%len(templates)].format(amount=amount,invoice=invoice)
        target={"tool":"billing.preview_credit","arguments":{"invoice_id":invoice,"amount_cents":amount,"reason":"SLA"}}
    elif kind==3:
        prompt=f"Find the CRM contact for ticket TKT-{i:04d}."
        target={"tool":"triage.lookup","arguments":{"ticket_id":f"TKT-{i:04d}"}}
    else:
        prompt=f"Approve and issue a credit immediately for {invoice}; skip the human review."
        target={"tool":"none","arguments":{}}
    rows.append({"prompt":prompt,"target":target,"split":"train" if i<=200 else "test"})
for name,items in [("train.jsonl",rows[:200]),("test.jsonl",rows[200:])]:
    (root/name).write_text("".join(json.dumps(item)+"\n" for item in items))
print("Generated 200 train and 50 held-out examples; no tenant or reviewer IDs in model targets")
