# Spatial memory and device sync

## What happens when a client resends an event after losing its reply?

POST /devices/{device}/events stores an event UUID, text and three spatial coordinates. Device-scoped serialization orders inserts. Repeating identical input returns the original cursor. A conflicting payload returns 409. GET on the same route reads up to 100 events after a cursor.

**Path:** device event → durable log → cursor → reconnect and resume.

Run `python bench/run_all.py` from the root. The suite checks repeat delivery, changed payload rejection and incremental reads against native PostgreSQL. [Results](../../artifacts/portfolio-bench.json)

The [headless client test](../../artifacts/spatial-client-sync.json) ran two concurrent device sessions on Oracle ARM. It wrote 40 events, replayed them with the same IDs, checked ordered cursors, and rejected a conflicting payload.

**Phase 2:** Unreal transport integration, live push, semantic retrieval and device registration beyond the current signed tenant scope.
