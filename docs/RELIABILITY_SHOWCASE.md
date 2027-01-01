# LeadPulse Reliability Showcase

A local staff desk for the fictional Kiteboard SaaS. [Demo script and discovery](DEMO_SCRIPT.md) · [Offer](SPRINT_OFFER.html) · [Fixture report](../showcase/REPORT.md) · [Raw results](../showcase/results.json)

## Run it

From the repository root in PowerShell, use the prepared Python 3.12 environment. For a fresh clone, first run `py -3.12 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. The fixture itself uses FastAPI, Pydantic 2, Uvicorn, standard Python SQLite with JSON functions and plain browser assets. Evaluation also uses the FastAPI test client. Pytest and pytest-asyncio run the suite. No Docker, cloud, .env or key needed for the showcase.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m showcase
```

Open http://127.0.0.1:8765 and paste the one-session staff key printed in the private terminal. Keep the terminal off screen. The key grants local demo staff access until the process exits. Lock clears the browser's in-memory copy. Use Ctrl+C to stop. Use `--port 8770 --db rehearsal.db` to start a separate rehearsal. Keep one process per file. Use a new filename for a clean desk.

Select **Supported**, check consent, submit and inspect the source before approval. **Unknown** leaves a blank draft. Use **Save edits** for routing or draft changes. **Reject** is terminal. **Timeout** requires approval, then retries automatically. **Replay duplicate** sends the same event ID. Submitting a new sample creates a fresh ID even when the text matches. **Permanent** enters **Exceptions** after approval. **Evaluation** reads the latest local JSON on desk refresh. Its dated pytest snapshot is static.

```powershell
& $py -m pytest showcase -q
& $py -m showcase.evaluate
```

Evaluation overwrites the two tracked report files, using a temporary database. Run between demos. Timing and timestamp differences are expected. The evaluator exits nonzero on failed operational drills. Inspect the decision table for regressions separately.

## What runs where

```text
Browser / synthetic sample + consent + UUID
  -> local FastAPI / bearer key selects tenant
  -> normalize -> classify -> retrieve Kiteboard FAQ v1 -> evidence gate
       | quote with ID or blank draft + reason
       v
  SQLite review row + ordered events
       | save / reroute / reject        (no connector)
       | approve -> durable job on same row
       v
  local polling worker -> sandbox tickets keyed by tenant + job
       | confirmed -> delivered
       | lost acknowledgement -> backoff -> retry same job
       | permanent error or exhausted attempts -> staff exceptions
```

The existing [callback form](../static/intake.html), [webhook and staff code](../app/api/webhook.py), [schemas](../app/models/schemas.py), [models](../app/database/models.py), dashboard, export, tenant auth, Alembic revisions through 006, Compose and production configuration stay unchanged. The pilot stores callback consent and administrator notification state in Postgres. Its [Redis worker](../app/services/crm_worker.py) resolves real CRM adapters. It does not provide the atomic review-to-sandbox handoff demonstrated here. Reusing that delivery path could contact vendors. This separate FastAPI entry point follows the existing server-rendered/static UI approach and reuses [GeminiProvider](../app/agent/gemini.py) only in opt-in mode. It deliberately has its own local staff key, SQLite storage and worker. No shared pilot sessions, queues, email, SMS, booking or CRM writes.

### API and boundaries

- GET / serves the shell. GET /assets/* serves local browser files. Other endpoints require `Authorization: Bearer <staff key>`. Bind only to loopback. The CLI maps one key to Kiteboard. Tests inject a second tenant. This is a single-operator demo with no role directory or per-person attribution.
- POST /requests accepts `{"id":"f43290a3-a593-49b2-bfaf-e28e4f4368ab","sample":"Supported","consent":true}`. Sample names are allowlisted. Blank, invalid and extra fields fail. The server resolves synthetic text, strips surrounding whitespace, derives route and stores a decision. The same tenant and event ID with a different sample gets 409.
- GET /desk returns this tenant's rows, events and matching tickets, plus the public fictional FAQ, samples, mode, worker health and benchmark summary. No tenant selector is accepted from the browser.
- POST /requests/{uuid} accepts e.g. `{"action":"save","route":"Specialist","draft":"","revision":2}`. Use the current history length as revision. A stale or terminal change returns 409. Unknown or other-tenant IDs return 404. Approve requires non-empty text. A human rewrite can depart from the source and needs manual validation. The evidence describes the suggestion, never a certification of edits.
- The fixture only quotes approved text. Multiple policies, insufficient detail, recognized injection patterns and mismatched evidence fail closed on the demonstrated examples. The browser escapes rendered strings. No tool dispatcher exists. Keyword filters are incomplete. The public API cannot accept arbitrary inbound prose. Staff edits are stored locally in plain text with basic pattern rejection, which cannot reliably detect sensitive data. Use synthetic text only.

### Delivery semantics

SQLite BEGIN IMMEDIATE serializes local transitions. Approval and job assignment commit together. The worker polls every 250 ms and claims a five-second lease. The mock helpdesk commits separately with a unique tenant/job key. Timeout deliberately delays acknowledgement after commit beyond the 600 ms async deadline. Two- and four-second backoffs allow at most three attempts. An expired lease is reclaimable on restart. After exhaustion or simulated 422, inspect **Exceptions**, compare job and ticket and reconcile manually. Inbound replay never reopens an exception. The worker timeout covers the asynchronous connector wait. Synchronous local SQLite operations have their own lock timeout.

This demonstrates idempotent effects for retained IDs in a shared local file. There is no exactly-once guarantee, cross-system transaction, immutable audit log, background service after shutdown or live vendor contract. A remote integration needs its own idempotency and reconciliation strategy. This small desk reads full histories and is unsuitable for sustained load.

### Optional model

Only after explicit billing and data authorization, start `python -m showcase --gemini-model MODEL_ID` in a clean environment and provide a dedicated key at the private prompt. The provider may veto a supported quote. Only the built-in question and quote go into the model prompt. Non-YES output or failure abstains. Local rules still handle all unsupported samples. Live inference can incur charges. No real key, model call, comparison, cost estimate or provider acceptance was verified here. The benchmark always uses fixture-v1. Never add real data, secrets or trace exports. Rotate a temporary staff key by restarting without SHOWCASE_STAFF_KEY. If using that optional override, inject a unique random value through a private process environment.

## Verification on 1 January 2027

GitHub main e9c9d5d was the base. The older local fix/pilot-readiness checkout diverged. No local changes were imported. The initial attempt without service settings had setup errors and was stopped. The completed clean comparison used separate disposable Postgres 16.16 databases and Redis 8.12.2 namespaces on Windows with Python 3.12.10. CI targets Linux and Redis 7. Docker Desktop was offline.

| Check | Result |
|---|---|
| Untouched base | 532 passed, 642 warnings |
| Feature suite | 549 passed, 636 warnings on final run, including existing deprecation warnings |
| Showcase only | 17 passed, including stale approval, rejection, exhausted backoff, simulated post-commit crash, isolation, invalid data and offline model failure |
| Schema and code | Alembic upgrade head and check passed. Ruff check passed |
| Original app | TestClient lifespan and /health returned 200 with database, migrations and Redis true. CRM worker false, intentionally stopped |
| Chrome against python -m showcase | Supported approval, unknown routing and rejection, delayed acknowledgement, duplicate event, benchmark panel, edited permanent failure and exception filter passed. Checked mobile width at 390 px |
| SQLite offline copy | Reopened a restored file and compared all four rows, histories and two tickets with the original |

For full reproduction provision fresh **disposable** Postgres and Redis services first. Use the example below only for those local test ports. Substitute your disposable endpoints as needed. The CI service setup is in [.github/workflows/ci.yml](../.github/workflows/ci.yml). Never point this at a shared or client system.

```powershell
$env:DATABASE_URL = 'postgresql+asyncpg://postgres@127.0.0.1:55439/postgres'
$env:TEST_DATABASE_URL = $env:DATABASE_URL
$env:REDIS_URL = 'redis://127.0.0.1:56389/0'
& $py -m alembic upgrade head
& $py -m alembic check
& $py -m pytest -q
```

### Read the measurements

[cases-v1](../showcase/cases-v1.psv) defines 10 development and 34 held-out questions. A required ID means quote that passage exactly. A dash means abstain. [operations-v1](../showcase/operations-v1.psv) adds 10 held-out API/worker drills using named sample inputs with the same intent/evidence labels as the corresponding development questions. The expected field gives the HTTP result or terminal outcome. The evaluator checks ticket and attempt counts where applicable. Development and evaluation were authored together, without tuning on held-out results. Some labels are debatable, including whether trial duration answers a personal end-date question. Preserve v1 when creating a new split.

First-hit retrieval defaults to the trial passage on misses. Guarded rules check intent, detail and evidence. On 34 held-out questions exact matches rose from 14 to 28. Unsupported drafts fell from 19/19 to 2/19. Coverage fell from 34/34 to 14/34. Of 14 drafts, 12 cited the right answer. Three supported questions lost drafts, and one correct abstention had the wrong intent. All 34 require staff. Unsupported acceptance here means a proposed draft, never an outgoing message. Decision p50/p95 was 23.2/63.6 µs versus 47.4/106.3 µs in this run. No HTTP, inference or delivery timing is included. All 10 separate drills passed. These synthetic results cannot establish model quality or client impact.

## Operations and release gates

Stop the process and wait for exit before copying the local .db. Keep the backup private. Copy it to a fresh name and run with --db pointing to that copy. Compare IDs, histories, exceptions and ticket counts. Pending jobs may resume, so never run two copies against a shared destination. Records persist until manually removed. Retain synthetic files only for the rehearsal, then remove the demo database and its backups when no longer needed. Deleting history also removes deduplication protection.

Rollback by stopping the showcase and using the original checkout or switching this clean clone back to main. No pilot migration, service reconfiguration or database downgrade is needed. See [runbook](RUNBOOK.md), [compliance](COMPLIANCE.md), [backup and restore](backup-restore.md) and [staging acceptance](STAGING_ACCEPTANCE.md) for the actual application.

- **Pass** · Local synthetic presentation and rerunnable fixture suite.
- **Fail** · Zero unsupported drafts. Two remain. Retain human supervision.
- **Pending** · Verify inbox receipt, provider-side records, worker operation and escalation ownership in an authorized staging tenant.
- **Pending** · Evaluate the agreed paid model on independently labeled, authorized redacted cases including cost and latency.
- **Pending** · Exercise production-like backup, restoration, reconciliation and rollback, review secrets, tenant access and retention, and complete legal/compliance review.

No real traffic, LeadPulse pilot deposit or production readiness claim before applicable gates pass.
