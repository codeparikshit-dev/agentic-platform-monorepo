"""Reproducible cohort report with explicit synthetic-data boundary."""
import argparse
import csv
import json
from pathlib import Path
import random
import statistics

FIELDS={"lead_id","period","channel","consent","response_minutes","qualified","booked","handling_minutes","opted_out"}
CHANNELS=("website","whatsapp","ad")


def pct(values,quantile):
    ordered=sorted(values)
    return ordered[int(quantile*(len(ordered)-1))]


def load(path):
    with path.open(newline="") as stream:
        reader=csv.DictReader(stream)
        if set(reader.fieldnames or [])!=FIELDS:
            raise ValueError("Unexpected CSV columns; use the anonymized event contract")
        rows=list(reader)
    by_id={}
    duplicates=0
    for row in rows:
        key=row["lead_id"]
        if not key.startswith("fixture-"):
            raise ValueError("Fixture only; no real client IDs in this artifact")
        if row["period"] not in ("before","after") or row["channel"] not in CHANNELS:
            raise ValueError("Invalid cohort")
        for field in ("consent","qualified","booked","opted_out"):
            if row[field] not in ("0","1"):
                raise ValueError("Invalid Boolean field")
            row[field]=int(row[field])
        for field in ("response_minutes","handling_minutes"):
            row[field]=int(row[field])
            if row[field]<0:
                raise ValueError("Negative duration")
        if row["booked"] and not row["qualified"]:
            raise ValueError("Booking without qualification")
        if key in by_id:
            if row!=by_id[key]:
                raise ValueError("Conflicting duplicate lead")
            duplicates+=1
        else:
            by_id[key]=row
    eligible=[r for r in by_id.values() if r["consent"]]
    return eligible,{"raw_rows":len(rows),"duplicate_rows":duplicates,
                     "excluded_no_consent":len(by_id)-len(eligible)}


def summary(rows):
    return {"leads":len(rows),"qualified_rate":round(sum(r["qualified"] for r in rows)/len(rows),4),
        "booking_rate":round(sum(r["booked"] for r in rows)/len(rows),4),
        "response_p50_minutes":pct([r["response_minutes"] for r in rows],.5),
        "response_p95_minutes":pct([r["response_minutes"] for r in rows],.95),
        "handling_hours_per_100_leads":round(sum(r["handling_minutes"] for r in rows)/60/len(rows)*100,2),
        "opt_out_rate":round(sum(r["opted_out"] for r in rows)/len(rows),4)}


def weighted_booking(groups,weights):
    return sum(weights[channel]*(sum(r["booked"] for r in groups[channel])/len(groups[channel]))
               for channel in CHANNELS)


def report(rows,metadata):
    cohorts={period:[r for r in rows if r["period"]==period] for period in ("before","after")}
    if any(len(cohorts[p])<50 for p in cohorts):
        raise ValueError("At least 50 eligible leads per cohort required")
    groups={p:{c:[r for r in cohorts[p] if r["channel"]==c] for c in CHANNELS} for p in cohorts}
    if any(not groups[p][c] for p in groups for c in CHANNELS):
        raise ValueError("Both cohorts need every channel")
    weights={c:len(groups["before"][c])/len(cohorts["before"]) for c in CHANNELS}
    before=weighted_booking(groups["before"],weights)
    after=weighted_booking(groups["after"],weights)
    rng=random.Random(73018)
    deltas=[]
    for _ in range(1000):
        sample={p:{c:rng.choices(groups[p][c],k=len(groups[p][c])) for c in CHANNELS} for p in cohorts}
        deltas.append((weighted_booking(sample["after"],weights)-weighted_booking(sample["before"],weights))*100)
    deltas.sort()
    return {"data_classification":"synthetic fixture; no client outcome claim",
        "design":"observational before/after; channel-standardized to baseline mix; no causal attribution",
        "validation":metadata,"cohorts":{p:summary(cohorts[p]) for p in cohorts},
        "baseline_channel_weights":{k:round(v,4) for k,v in weights.items()},
        "channel_standardized_booking_delta_percentage_points":round((after-before)*100,2),
        "bootstrap_95_percent_interval_pp":[round(deltas[25],2),round(deltas[975],2)],
        "paid_api_spend_usd":0,"infrastructure_cost_usd":None,
        "revenue_impact_usd":None,"next_evidence":"approved anonymized client data and contemporaneous control cohort"}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input",default=str(Path(__file__).with_name("synthetic-leads.csv")))
    p.add_argument("--output",default="artifacts/customer-outcomes-synthetic.json")
    args=p.parse_args()
    data=report(*load(Path(args.input)))
    target=Path(args.output)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps({"leads":{k:v["leads"] for k,v in data["cohorts"].items()},
        "booking_delta_pp":data["channel_standardized_booking_delta_percentage_points"],
        "data_classification":data["data_classification"]}))
