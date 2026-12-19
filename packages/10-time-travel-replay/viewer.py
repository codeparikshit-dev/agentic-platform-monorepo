"""Render the replay benchmark as a self-contained, read-only timeline."""
import html
import json
from pathlib import Path

root=Path(__file__).resolve().parents[2]
report=json.loads((root/"artifacts/replay-bench.json").read_text())
columns=[]
for label,events in report["events"].items():
    rows=[]
    for event in events:
        detail=json.dumps(event["payload"],sort_keys=True)
        rows.append(f"<tr><td>{event['step']}</td><td>{html.escape(event['kind'])}</td><td><code>{html.escape(detail)}</code></td></tr>")
    columns.append(f"<section><h2>{html.escape(label.title())}</h2><table><tr><th>Step</th><th>Kind</th><th>Receipt / result</th></tr>{''.join(rows)}</table></section>")
document=f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Workflow replay trace</title><style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:auto;padding:2rem;background:#f8f7f3;color:#133b3a}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:1rem}}table{{border-collapse:collapse;width:100%;table-layout:fixed}}td,th{{border:1px solid #aab;padding:.5rem;vertical-align:top;overflow-wrap:anywhere}}td:first-child{{width:3rem}}td:nth-child(2){{width:6rem}}code{{font-size:.75rem}}</style>
<h1>Failure at step 4, fork after step 3</h1><p>Steps 1–3 were copied from the append-only ledger. The billing credit receipt is identical in both branches; the adapter was called once per earlier step.</p>
<main>{''.join(columns)}</main></html>"""
(root/"artifacts/replay-viewer.html").write_text(document)
print(root/"artifacts/replay-viewer.html")
