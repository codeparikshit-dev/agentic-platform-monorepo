"""Disposable million-row Postgres eval data drill; no model calls or client data."""
import argparse
import json
from pathlib import Path
import secrets
import statistics
import subprocess
import time

root=Path(__file__).resolve().parents[2]


def sql(project,query):
    result=subprocess.run(["docker","compose","-p",project,"exec","-T","postgres",
        "psql","-X","-q","-v","ON_ERROR_STOP=1","-U","postgres","-d","platform","-At"],
        cwd=root,input=query,text=True,capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr[-800:])
    return result.stdout.strip()


def ms(project,query):
    start=time.perf_counter()
    value=sql(project,query)
    return value,round((time.perf_counter()-start)*1000,2)


def rollup(schema):
    return f"""TRUNCATE {schema}.rollup;
    INSERT INTO {schema}.rollup
    SELECT e.tenant,e.run_id,v.version,
      sum(CASE WHEN l.label IS NULL THEN (e.score>=v.threshold)::int ELSE l.label END)::bigint,
      count(*)::bigint
    FROM {schema}.events e
    CROSS JOIN (VALUES (1,60),(2,70)) v(version,threshold)
    LEFT JOIN {schema}.late_labels l ON l.tenant=e.tenant AND l.case_id=e.case_id
    GROUP BY e.tenant,e.run_id,v.version;"""


def plan_relations(node):
    result=[]
    if isinstance(node,dict):
        if "Relation Name" in node:
            result.append(node["Relation Name"])
        for value in node.values():result.extend(plan_relations(value))
    elif isinstance(node,list):
        for value in node:result.extend(plan_relations(value))
    return result


def run(project):
    schema="evalscale_"+secrets.token_hex(4)
    created=False
    try:
        sql(project,f"CREATE SCHEMA {schema};")
        created=True
        setup=f"""CREATE TABLE {schema}.events(
          tenant int NOT NULL,run_id int NOT NULL,case_id int NOT NULL,
          event_day int NOT NULL,score int NOT NULL
        ) PARTITION BY RANGE(event_day);
        CREATE TABLE {schema}.events_d0 PARTITION OF {schema}.events FOR VALUES FROM (0) TO (1);
        CREATE TABLE {schema}.events_d1 PARTITION OF {schema}.events FOR VALUES FROM (1) TO (2);
        CREATE TABLE {schema}.events_d2 PARTITION OF {schema}.events FOR VALUES FROM (2) TO (3);
        CREATE TABLE {schema}.events_d3 PARTITION OF {schema}.events FOR VALUES FROM (3) TO (4);
        CREATE INDEX ON {schema}.events(tenant,run_id,event_day);
        CREATE TABLE {schema}.late_labels(tenant int,case_id int PRIMARY KEY,label int NOT NULL);
        CREATE TABLE {schema}.rollup(tenant int,run_id int,version int,passed bigint,total bigint,
          PRIMARY KEY(tenant,run_id,version));"""
        sql(project,setup)
        _,load_ms=ms(project,f"""INSERT INTO {schema}.events
          SELECT (g%5)+1,(g%2)+1,g,g%4,g%100 FROM generate_series(1,1000000) g;""")
        total=int(sql(project,f"SELECT count(*) FROM {schema}.events"))
        if total!=1000000:raise AssertionError("Synthetic load count")
        _,initial_ms=ms(project,rollup(schema))
        initial=int(sql(project,f"SELECT sum(passed) FROM {schema}.rollup WHERE tenant=1 AND version=1"))
        labels=int(sql(project,f"""WITH inserted AS (
            INSERT INTO {schema}.late_labels(tenant,case_id,label)
            SELECT tenant,case_id,(score%2) FROM {schema}.events WHERE tenant=1 ORDER BY case_id LIMIT 10000
            RETURNING 1) SELECT count(*) FROM inserted;"""))
        _,recompute_ms=ms(project,rollup(schema))
        after=int(sql(project,f"SELECT sum(passed) FROM {schema}.rollup WHERE tenant=1 AND version=1"))
        if labels!=10000 or initial==after:raise AssertionError("Late labels did not change metric")
        raw=f"""SELECT e.tenant,e.run_id,v.version,
            sum(CASE WHEN l.label IS NULL THEN (e.score>=v.threshold)::int ELSE l.label END)::bigint AS passed,
            count(*)::bigint AS total
          FROM {schema}.events e CROSS JOIN (VALUES (1,60),(2,70)) v(version,threshold)
          LEFT JOIN {schema}.late_labels l ON l.tenant=e.tenant AND l.case_id=e.case_id
          GROUP BY e.tenant,e.run_id,v.version"""
        mismatches=int(sql(project,f"""SELECT count(*) FROM ({raw}) r
          FULL JOIN {schema}.rollup m USING(tenant,run_id,version)
          WHERE r.passed IS DISTINCT FROM m.passed OR r.total IS DISTINCT FROM m.total;"""))
        if mismatches:raise AssertionError(f"Derived metric mismatch: {mismatches}")
        q=f"SELECT count(*),round(avg(score),2) FROM {schema}.events WHERE tenant=1 AND run_id=1 AND event_day=0"
        latencies=[ms(project,q)[1] for _ in range(30)]
        explain=json.loads(sql(project,"EXPLAIN (FORMAT JSON) "+q))[0]["Plan"]
        scanned=[r for r in plan_relations(explain) if r.startswith("events_d")]
        if scanned!=["events_d0"]:raise AssertionError(f"Partition pruning failed: {scanned}")
        storage=int(sql(project,f"""SELECT coalesce(sum(pg_total_relation_size(inhrelid)),0)
            FROM pg_inherits WHERE inhparent='{schema}.events'::regclass"""))
        sql(project,f"DELETE FROM {schema}.events WHERE tenant=5;")
        sql(project,f"DELETE FROM {schema}.late_labels WHERE tenant=5;")
        sql(project,f"DELETE FROM {schema}.rollup WHERE tenant=5;")
        remaining=int(sql(project,f"""SELECT
          (SELECT count(*) FROM {schema}.events WHERE tenant=5)+
          (SELECT count(*) FROM {schema}.late_labels WHERE tenant=5)+
          (SELECT count(*) FROM {schema}.rollup WHERE tenant=5)"""))
        if remaining:raise AssertionError("Tenant deletion did not reach derived data")
        return {"environment":"Oracle ARM PostgreSQL 16 disposable schema",
            "data_classification":"deterministic synthetic rows; no client data",
            "raw_events":total,"partitions":4,"late_labels":labels,
            "late_label_metric_delta":after-initial,"metric_versions":[1,2],
            "derived_vs_raw_mismatches":mismatches,"tenant_delete_remaining_rows":remaining,
            "partition_pruning_scans":scanned,"partition_storage_bytes":storage,
            "load_ms":load_ms,"initial_rollup_ms":initial_ms,"recompute_ms":recompute_ms,
            "slice_psql_roundtrip_p50_ms":round(statistics.median(latencies),2),
            "slice_psql_roundtrip_p95_ms":sorted(latencies)[int(.95*(len(latencies)-1))],
            "slice_psql_roundtrip_trials":len(latencies),"model_api_calls":0,
            "cleanup":"disposable schema dropped after run"}
    finally:
        if created:
            sql(project,f"DROP SCHEMA {schema} CASCADE;")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--project",default="agentic-platform")
    parser.add_argument("--output",default="artifacts/eval-scale.json")
    args=parser.parse_args()
    result=run(args.project)
    path=root/args.output
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
