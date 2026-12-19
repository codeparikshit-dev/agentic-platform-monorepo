"""Seeded, wholly synthetic lead-event fixture. Contains no client records."""
import csv
from pathlib import Path
import random

root=Path(__file__).resolve().parent
rng=random.Random(20261219)
rows=[]
channels=("website","whatsapp","ad")
for period in ("before","after"):
    for i in range(300):
        channel=rng.choices(channels,weights=(5,3,2) if period=="before" else (3,3,4))[0]
        consent=int(rng.random()>.05)
        response=max(1,round(rng.expovariate(1/(180 if period=="before" else 45))))
        qualified=int(rng.random()<(0.45 if period=="before" else 0.55))
        booked=int(bool(qualified) and rng.random()<(0.22 if period=="before" else 0.29))
        handling=max(1,round(rng.gauss(18 if period=="before" else 11,3)))
        opted_out=int(rng.random()<(0.035 if period=="before" else 0.03))
        rows.append({"lead_id":f"fixture-{period}-{i:04d}","period":period,"channel":channel,
                     "consent":consent,"response_minutes":response,"qualified":qualified,
                     "booked":booked,"handling_minutes":handling,"opted_out":opted_out})
rows.extend(rows[i].copy() for i in range(5))
path=root/"synthetic-leads.csv"
with path.open("w",newline="") as stream:
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(f"Wrote {len(rows)} synthetic rows to {path.name}")
