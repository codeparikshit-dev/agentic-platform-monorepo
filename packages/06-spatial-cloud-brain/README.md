# Spatial memory and device sync

## What happens when a client resends an event after losing its reply?

POST /devices/{device}/events stores an event UUID, text and three spatial coordinates. Device-scoped serialization orders inserts. Repeating identical input returns the original cursor. A conflicting payload returns 409. GET on the same route reads up to 100 events after a cursor.

**Path:** device event → durable log → cursor → reconnect and resume.

Run `python bench/run_all.py` from the root. The suite checks repeat delivery, changed payload rejection and incremental reads against native PostgreSQL. [Results](../../artifacts/portfolio-bench.json)

**Phase 2:** Unreal transport integration, live push, semantic retrieval and authenticated device registration.
