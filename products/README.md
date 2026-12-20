# Product Studio

Five initial full-stack applications sharing Django 5.2 LTS, PostgreSQL and a responsive, progressively enhanced interface. The design follows the supplied video references: cream surfaces, editorial typography, restrained motion, original illustrated objects, and layouts adapted for small screens. No source or branding was copied from the videos.

| Product | Implemented workflows | Not implemented / not a production claim |
| --- | --- | --- |
| Nexora | Search and category filtering, persistent bags, server-priced sandbox orders, stock locks, receipt replay, order history | Real payments, subscriptions, seller onboarding and settlement |
| Orbit | Shared tasks, version-checked moves, messages, private UTF-8 document uploads/downloads | WebSocket presence, drag-and-drop, expiring external shares, arbitrary binary-file vault |
| BookFlow | Future appointment slots, atomic reservation, cancellation, shared contacts and pipeline stages | Calendar/email/SMS integration, AI scheduling, healthcare compliance |
| HirePilot | Searchable illustrative vacancies, private applications, application status and notes | External job ingestion, job notifications, AI evaluation or real employer submissions |
| LedgerMind | Private ledger, atomic CSV imports, duplicate suppression, CSV export, monthly budgets and over-budget indicators | Banking connections, recurring workers, financial advice |

These are working initial products, **not five complete commercial SaaS businesses**. The existing twenty platform packages remain separate; their lab measurements do not certify these interfaces.

## Run locally

Use an isolated Python environment and install `requirements.txt`. Set `PRODUCT_SECRET_KEY` to a locally generated random value and `PRODUCT_DEBUG=1`. SQLite is supported for UI development only; it does not validate PostgreSQL row locking.

```sh
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py test studio
# Supply a private strong password through PRODUCT_ACCOUNT_PASSWORD.
python manage.py provision_studio --user your-name --space "Your studio"
python manage.py runserver 127.0.0.1:8020
```

Open `/products/`. Account provisioning creates fictional products, tasks, vacancies and seven days of appointment slots. No real messages or payments are sent. Existing accounts cause a safe stop; passwords are never overwritten by this command. Public registration is disabled. Django's private admin can provision additional members and content; keep it accessible only through an SSH tunnel.

## Production boundary

The ARM container is unprivileged, read-only, capability-free, resource-capped and published only on `127.0.0.1:8020`. Caddy proxies `/products/` over the internal edge network and overwrites forwarding headers. The original platform APIs stay private. Caddy denies the product admin and health routes publicly. Public pages and authenticated application pages use no third-party scripts, fonts or analytics.

Sessions use Secure, HttpOnly and SameSite cookies. Django validates CSRF and Host/Origin, escapes template content and redirects HTTP to HTTPS. CSP disallows inline scripts, external sources and framing. Workspace membership is loaded server-side. Editors and owners may mutate records; viewers may read. Financial records and applications are additionally scoped to the signed-in user. There is no external OIDC/passkey provider or email password-reset workflow.

PostgreSQL stores rate-limit counters shared across workers. Login is limited to ten attempts per client IP per minute; mutations to sixty per principal and route per minute. The trusted proxy must overwrite `X-Real-IP`. This is not a network-level DDoS defense. Run `python manage.py maintenance` daily to remove expired sessions and old limiter buckets.

`studio_migrator` owns the private schema; `studio_app` receives only table DML and sequence permissions. The runtime receives no migration password or platform signing keys. Its database hostname is unique because the two attached Docker networks each have a `postgres` alias. Workspace isolation is application-enforced, not PostgreSQL RLS. Operator administration is a separate trusted capability.

## Verification and release

`ops/test-postgres.sh` runs the suite against a disposable internal PostgreSQL container, including two twelve-worker races. It never points tests at the live database. CI repeats those tests and the dependency audit. The production-manifest test requires `collectstatic` first.

`python manage.py http_smoke` creates a uniquely named synthetic workspace, logs in over the actual HTTPS origin, submits CSRF-protected forms for all five products, verifies the resulting database state and removes only its synthetic records. It tests checkout replay, task transitions, appointments, application tracking, personal ledger writes and denial of direct billing-table access.

`ops/release.sh` validates Compose, preserves the previous image, builds and scans the candidate, backs up the platform database, runs migrations with separate credentials, and waits for application/database health. A failed container start restores the previous image. **Schema migrations are not rolled back**; this release path requires reviewed additive migrations. Pin and retain image artifacts for stronger disaster-recovery guarantees.

`ops/scan.py` rejects incomplete evidence, critical findings and high findings with published fixes. Unfixed high findings remain explicit risks. A clean gate is not a zero-vulnerability claim.

The `studio` schema is inside `platform`, so the existing database backup includes product records and text documents. Off-host Windows replication is encrypted with DPAPI and depends on that PC/user profile being available. Full-host restoration still requires separate recovery of secrets, configuration and model assets. Do not claim a verified full-host RTO.

## Release limits

Use provisioned accounts and synthetic data for the initial public showcase. Customer launch still needs the product-specific integrations above, independent visual/mobile acceptance, operational alert delivery, realistic sustained load, credential recovery/rotation procedures, a full-host recovery exercise and review of remaining image risks. Health checks and synthetic tests are evidence for their specific paths, not a blanket certification.
