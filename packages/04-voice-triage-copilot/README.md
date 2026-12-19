# Voice and messaging triage

## Where does an uncertain customer request go?

Send a JSON message with contact and transcript to /ws or POST /triage. The service resolves a CRM contact within the signed token's tenant in PostgreSQL and routes billing, urgent and unknown-contact requests to human review. POST /handoff/credit starts a revenue workflow for later approval.

**Path:** transcript → CRM lookup → queue or human review → optional revenue workflow.

Run `python bench/run_all.py` from the root. The suite sends a refund request over a test WebSocket and checks the contact and escalation route. [Results](../../artifacts/portfolio-bench.json)

The `/audio` WebSocket accepts a WAV clip, transcribes it with local whisper.cpp, resolves the CRM contact, and returns a Kokoro WAV reply. A [synthetic audio run](../../artifacts/voice-demo.json) on Oracle ARM recognized a refund request and routed it to human review. [Play the audio demo](../../artifacts/voice-demo.mp4).

The [authenticated ARM smoke test](../../bench/secure_smoke.py) confirms a different tenant cannot resolve the demo CRM ID, while the demo tenant can.

**Phase 2:** production CRM connectors, authenticated telephony, session streaming and human handoff tracking. The audio demo used synthetic speech and a seeded CRM contact.
