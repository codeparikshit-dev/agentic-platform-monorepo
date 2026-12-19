# Voice and messaging triage

## Where does an uncertain customer request go?

Send a JSON message with contact and transcript to /ws or POST /triage. The service resolves a seeded CRM contact in PostgreSQL and routes billing, urgent and unknown-contact requests to human review. POST /handoff/credit starts a revenue workflow for later approval.

**Path:** transcript → CRM lookup → queue or human review → optional revenue workflow.

Run `python bench/run_all.py` from the root. The suite sends a refund request over a test WebSocket and checks the contact and escalation route. [Results](../../artifacts/portfolio-bench.json)

**Phase 2:** live STT/TTS and media sessions, production CRM connectors, authenticated handoffs and live telephony.
