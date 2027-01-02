# LeadPulse Reliability Showcase

A local staff desk for the fictional Kiteboard SaaS. [Demo script and discovery](DEMO_SCRIPT.md) · [Offer](SPRINT_OFFER.html) · [Fixture report](../showcase/REPORT.md) · [Raw results](../showcase/results.json)

## Run it

From the repository root in PowerShell, use the prepared Python 3.12 environment. For a fresh clone, first run `py -3.12 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. The fixture itself uses FastAPI, Pydantic 2, Uvicorn, standard Python SQLite with JSON functions and plain browser assets. Evaluation also uses the FastAPI test client. Pytest and pytest-asyncio run the suite. No Docker, cloud, .env or key needed for the showcase.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m showcase
```

Open http://127.0.0.1:8765 and paste the one-session staff key printed in the private terminal. Keep the terminal off screen. The key grants local demo staff access until the process exits. Lock clears the browser's in-memory copy. Use Ctrl+C to stop. Use `--port 8770 --db rehearsal.db` to start a separate rehearsal. Keep one process per file. Use a new filename for a clean desk.

Select **Supported**, check consent, submit and inspect the source before approval. **Unknown** leaves a blank draft. Use **Save edits** for routing or draft changes. **Reject** is terminal. **Timeout** requires approval, then retries automatically. **Replay duplicate** sends the same event ID. Submitting a new sample creates a fresh ID even when the text matches. **Permanent** enters **Exceptions** after approval. **Evaluation** displays a dated, aggregate-only comparison. Expand **Run details and local tests** for the latest fixture timings and sandbox drills from the local report, plus a dated pytest count. Opening the panel does not contact Google. Neither rerunning the fixture nor starting the desk with a different provider replaces the saved comparison.

```powershell
& $py -m pytest showcase -q
& $py -m showcase.evaluate
```

Evaluation overwrites the two tracked report files, using a temporary database. Run between demos. Timing and timestamp differences are expected. The evaluator exits nonzero on failed operational drills. Inspect the decision table for regressions separately.

For a read-only evaluation of the [20-question challenge](../showcase/CHALLENGE.md), run `python -m showcase.evaluate --challenge`. This separate internal set has eight answerable questions and twelve requiring abstention. The fixture scored 13/20 and proposed five unsupported drafts. No Gemini measurement exists for these questions. Keep their scores separate from the saved comparison.

If the local fixture report is missing, unreadable or malformed, the desk keeps working and the saved comparison remains visible. Restore or regenerate the report, then reload the desk and sign in again to see the local metrics.

### Rejection regression checks

After a web asset update, reload the desk and sign in again. Existing SQLite rows need no migration. In **Review**, the job field says **Awaiting approval**. Rejecting a request closes it immediately. The history shows **Rejected · no job created** with zero attempts and zero tickets. Replay preserves that state. A delivered or failed integration retains its actual job ID.

The browser checks use a temporary SQLite file, a random loopback port, an ephemeral staff key and Playwright's headless Chromium. Playwright is an optional test dependency. Without the package, pytest skips the browser module. To include it in a fresh environment, run these commands before pytest.

```powershell
& $py -m pip install playwright==1.58.0
& $py -m playwright install chromium --only-shell
& $py -m pytest showcase -q -rs
```

### Verify CI results

In [Backend](../.github/workflows/ci.yml), inspect both jobs for the same commit.

- **Synthetic desk (Chromium)** installs Playwright 1.58 on Ubuntu 24.04 and runs the desk against a temporary loopback server. The JUnit check requires both rejection cases, successful and failed delivery, and the saved benchmark dialog to pass exactly once. A missing, duplicate or skipped required case fails the job. Look for `Verified 5 required Chromium cases.` and download `browser-junit` to inspect the individual outcomes.
- **test** runs the remaining suite, including all 44 questions under both fixture methods, challenge regressions and ten isolated sandbox drills. The regression tests write reports to temporary storage, ignore variable timings and check each decision and trace. A matching aggregate score alone cannot pass the comparison. The artifact is `junit`.

To reproduce the browser job after installing Playwright, run these commands from the repository root. Use a fresh report path to avoid reading stale results.

```powershell
$report = Join-Path $env:TEMP ("desk-" + [guid]::NewGuid() + ".xml")
& $py -m pytest -vv -rs showcase/test_desk_browser.py "--junitxml=$report"
if ($LASTEXITCODE -ne 0) { throw "Browser tests failed" }
& $py -m showcase.check_browser $report
```

When intentionally renaming a scenario, review the expected names in [check_browser.py](../showcase/check_browser.py). Investigate case-level changes before updating any saved expectations. Keep historical measurements dated and version new question sets separately.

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
       | lost acknowledgement or busy sandbox -> backoff -> retry same job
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

Overlapping submissions with the same tenant and event ID wait for the first intake to finish before checking for an existing decision. This avoids redundant suggestions within one desk process. A crash or failed write before the decision commits can still require another suggestion.

Desk reads use a snapshot without reserving the writer. A busy database can return HTTP 503 with a one-second retry hint. Retry intake with the same event ID. In the desk, leave the sample selected and press **Submit request** again. For an uncertain review outcome, reload and check the history before retrying.

SQLite BEGIN IMMEDIATE serializes local transitions. Approval and job assignment commit together. The worker polls every 250 ms and claims a five-second lease. The mock helpdesk commits separately with a unique tenant/job key. Timeout deliberately delays acknowledgement after commit beyond the 600 ms async deadline. Two- and four-second backoffs allow at most three attempts. An expired lease is reclaimable on restart. After exhaustion or simulated 422, inspect **Exceptions**, compare job and ticket and reconcile manually. Inbound replay never reopens an exception. The worker timeout covers the asynchronous connector wait. Synchronous local SQLite operations have their own lock timeout.

This demonstrates idempotent effects for retained IDs in a shared local file. There is no exactly-once guarantee, cross-system transaction, immutable audit log, background service after shutdown or live vendor contract. A remote integration needs its own idempotency and reconciliation strategy. This small desk reads full histories and is unsuitable for sustained load.

### Optional model

The default desk needs no Gemini credentials. With data and billing authorization, run `python -m showcase --gemini-model MODEL_ID` in a clean environment and enter a dedicated key privately. The model checks only the built-in question and proposed quote. It can veto a draft, but cannot recover a draft that the rules withheld. Non-YES output or provider failure leads to abstention. No staff edits go to the model. Keep secrets and trace exports private. Restart without SHOWCASE_STAFF_KEY to rotate the temporary staff key.

## Verification on 1 January 2027

GitHub main e9c9d5d was the base. The older local fix/pilot-readiness checkout diverged. No local changes were imported. The initial attempt without service settings had setup errors and was stopped. The completed clean comparison used separate disposable Postgres 16.16 databases and Redis 8.12.2 namespaces on Windows with Python 3.12.10. CI targets Linux and Redis 7. Docker Desktop was offline.

| Check | Result |
|---|---|
| Untouched base | 532 passed, 642 warnings |
| Feature suite | 561 passed, 642 warnings including existing deprecation warnings. The browser and workflow tests were also rerun separately. |
| Showcase only | 29 passed including 18 workflow tests, six offline evaluator tests and five browser tests. These cover rejection, replay, reload, store restart, job IDs, the benchmark table, mobile width and opening the panel without network calls. |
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

First-hit retrieval defaults to the trial passage on misses. Guarded rules check intent, detail and evidence. On 34 held-out questions exact matches rose from 14 to 28. Unsupported drafts fell from 19/19 to 2/19. Coverage fell from 34/34 to 14/34. Of 14 drafts, 12 cited the right answer. Three supported questions lost drafts, and one correct abstention had the wrong intent. All 34 require staff. Unsupported acceptance here means a proposed draft, never an outgoing message. The [report](../showcase/REPORT.md) measures decision latency only, excluding HTTP, inference and delivery. All 10 separate drills passed. These synthetic results cannot establish model quality or client impact.

### Review of the six held-out misses

The 1 January rerun kept the v1 cases, labels, FAQ and decision rules unchanged. All decisions and drill outcomes matched the prior run. The JSON now records the reason and retrieved IDs, and the report shows both intents so a correct abstention with a classification miss is visible.

| Cases | Observation | Interpretation |
|---|---|---|
| Q30, Q31 | The system quoted trial duration for a retention question and invoice location for an address change. | Both quotes are authentic. Neither answers the requested operation. A topical match and question word alone are insufficient evidence. |
| Q14 | The duration passage was retrieved but the system abstained on a personal end date. | Scored as a miss under v1. A duration alone cannot establish the date without a start date. Have an independent reviewer adjudicate the label before a future split. |
| Q16, Q19 | The plural receipt query retrieved nothing. The singular query found the invoice passage but failed the detail check. | These are different failure stages. Also confirm whether the product actually treats receipts and invoices as equivalent. |
| Q36 | The system abstained but classified a mixed trial and receipt question as trial only. | Safe action, incorrect intent. The second topic was missing at retrieval. |

For a future iteration, collect independent development examples and have the policy owner define supported operations and required account context. Freeze a new unseen test set before changing the rules. Do not use these six cases to optimize v1.

### Live evaluation status

The panel records one completed synthetic run on 1 January 2027 with Gemini 3.5 Flash-Lite. The fixture command remains entirely local. The separate live evaluator checks candidate quotes and has no connection to the delivery worker.

| Group | Decisions | Rules correct | Gemini checks | Vetoes | Rules + Gemini correct |
|---|---:|---:|---:|---:|---:|
| Development | 10 | 10 | 3 | 0 | 10 |
| Held out | 34 | 28 | 14 | 2 | 30 |

Gemini declined Q30 and Q31. The 12 other held-out drafts retained valid citations. The combined workflow proposed 12/34 drafts and produced zero unsupported drafts among the 19 questions labeled for abstention. Rules had already withheld 17 of those 19. Q14, Q16, Q19 and Q36 remained misses because the rules produced no candidate. This is a single small, internally labeled test of a combined system. It does not establish standalone model accuracy, production safety or future error rates.

Median and nearest-rank p95 over the 14 held-out model checks were 962 ms and 3,092.2 ms. The latter is the maximum in this sample. The completed run used 710 input and 17 output tokens across all 17 calls. Billed cost was unavailable. Excluded runs include two authentication failures and the one-question smoke test.

#### Reproduction

Run `python -m showcase.evaluate_gemini --check` for an offline dataset check. For an authorized, potentially billable repeat, use `python -m showcase.evaluate_gemini` in a private interactive terminal without a .env file. Type TEST, paste the dedicated key once into the hidden prompt and review Q1. Type RUN to continue or press Enter to stop. The optional `--single` flag stops after Q1. No credentials belong in command arguments, browser fields, source files or chat.

The evaluator saves private results outside the web assets in the Git-ignored `docs/eval/results/` folder. Keep these files local. For any future update, verify complete status, 44 matching case IDs, frozen labels, identical fixture decisions and 17 completed checks. Update only the reviewed aggregate figures in the dialog, script and tests together. Never serve a raw report. The repository's separate `python -m scripts.live_eval` conversation suite is outside this benchmark.

## Operations and release gates

Stop the process and wait for exit before copying the local .db. Keep the backup private. Copy it to a fresh name and run with --db pointing to that copy. Compare IDs, histories, exceptions and ticket counts. Pending jobs may resume, so never run two copies against a shared destination. Records persist until manually removed. Retain synthetic files only for the rehearsal, then remove the demo database and its backups when no longer needed. Deleting history also removes deduplication protection.

Rollback by stopping the showcase and using the original checkout or switching this clean clone back to main. No pilot migration, service reconfiguration or database downgrade is needed. See [runbook](RUNBOOK.md), [compliance](COMPLIANCE.md), [backup and restore](backup-restore.md) and [staging acceptance](STAGING_ACCEPTANCE.md) for the actual application.

- **Pass** · Local synthetic presentation and rerunnable fixture suite.
- **Observed** · The fixture produced two unsupported drafts. Gemini blocked both in this synthetic run. Retain human supervision.
- **Pending** · Verify inbox receipt, provider-side records, worker operation and escalation ownership in an authorized staging tenant.
- **Pending** · Evaluate the agreed paid model on independently labeled, authorized redacted cases including cost and latency.
- **Pending** · Exercise production-like backup, restoration, reconciliation and rollback, review secrets, tenant access and retention, and complete legal/compliance review.

No real traffic, LeadPulse pilot deposit or production readiness claim before applicable gates pass.
