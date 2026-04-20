# Prompt History

A chronological log of every significant prompt used in this project.
Purpose: reproducibility, audit trail, and context for future contributors.

> **Note:** Prompts below are reconstructed from session notes. Exact tokens were not
> preserved verbatim — these are close paraphrases capturing the directive, constraints,
> and acceptance criteria as issued.

---

## Entry 001 — Requirements Discovery
**Date:** 2026-04-20
**Phase:** Discovery
**Prompt (reconstructed):**
> You are helping me build a product from the following brief. Read it carefully, then do
> the following:
> 1. Identify every ambiguity, assumption, and missing specification — across users, data
>    sources, alert logic, notification channels, the admin view, scale, and operations.
> 2. Produce a numbered list of open questions, grouped by domain. For each, explain why it
>    matters and what the two or three plausible answers are.
> 3. Produce an assumption register: things the brief implies but does not state, flagged as
>    safe or risky.
> 4. Define an MVP floor — the minimum set of features that satisfies the brief without
>    gold-plating.
> 5. Recommend a 24-hour build scope. Be explicit about what you are deferring and why.
>
> Do not design anything yet. No schema, no API, no tech choices. Discovery only.
>
> Brief: [full brief text pasted]

**Outcome:** 45 open questions across 7 domains, 13-entry assumption register, MVP floor
definition, 24-hour scope recommendation, and a prioritised top-10 stakeholder question list.
**Output:** `QUESTIONS.md`, `ASSUMPTION_REGISTER.md`, `DECISION_LOG.md` scaffolded.

---

## Entry 002 — Documentation Initialisation
**Date:** 2026-04-20
**Phase:** Discovery
**Prompt (reconstructed):**
> Create the project documentation structure. Make `/docs/` the root. Create the following
> files with the content we have so far: `QUESTIONS.md` (45 questions),
> `ASSUMPTION_REGISTER.md` (13 entries), `DECISION_LOG.md` (scaffold only — headers, no
> decisions yet), `PROMPT_HISTORY.md` (this file, with Entry 001 logged), and a
> `/docs/decisions/` subdirectory for ADRs. Also create a top-level `README.md` with a
> one-paragraph description.
>
> No architecture, no code, no decisions. The repository should be in discovery state
> after this commit.

**Outcome:** Full `/docs/` structure created. Repository committed in discovery state
with no implementation started.
**Output:** Full `/docs/` structure, `README.md`.

---

## Entry 003 — Self-Directed Question Resolution
**Date:** 2026-04-20
**Phase:** Discovery → Scope Lock
**Prompt (reconstructed):**
> All 45 questions are in `QUESTIONS.md`. Resolve every single one now. Use this rule
> throughout: choose the simplest option that satisfies the brief; prefer what can be
> built in hours, not days. If a question requires a paid API, compliance work, or an
> enterprise feature to answer properly, mark it DEFERRED. Otherwise make a call and
> commit to it. For each decision, record: the question, your decision, the rationale in
> one sentence, and the alternatives you explicitly rejected. Populate all 45 rows of
> `DECISION_LOG.md`.

**Outcome:** 41 questions DECIDED, 4 DEFERRED (Q3.4 market data, Q3.6 historical events,
Q5.5 audit log, Q6.4 compliance).

**Rejected during this phase:**
- **JWTs → rejected.** Considered for auth tokens. Stateless tokens require a blocklist
  for immediate revocation, defeating the main benefit. JWT algorithm configuration adds
  complexity for no gain at <100 users. Decision: UUID session tokens stored in the
  `sessions` table with 30-day expiry.
- **Celery + Redis → rejected.** Considered for background polling. The workload is one
  job every 5 minutes with a runtime under 10 seconds — a message broker adds zero value
  and two new services. Decision: APScheduler running in-process inside FastAPI.
- **Slack OAuth app → rejected.** Considered to allow users to pick a Slack channel in-app.
  Requires registering a Slack app, maintaining OAuth credentials, and handling per-user
  install flows — unjustifiable complexity for a prototype. Decision: per-user incoming
  webhook URL pasted in account settings.
- **HTML email templates → rejected.** HTML email rendering is inconsistent across clients
  and creates a template maintenance burden. Decision: plain-text email only.

**Output:** `QUESTIONS.md` fully resolved; `DECISION_LOG.md` populated with 45 rows.

---

## Entry 004 — Architecture Documentation Pass
**Date:** 2026-04-20
**Phase:** Scope Lock → Implementation Ready
**Prompt (reconstructed):**
> All 45 questions are now resolved. Produce the full pre-implementation documentation
> set in parallel:
> - `docs/ARCHITECTURE.md` — system overview, component diagram, polling cycle data flow,
>   auth flow, deployment model
> - `docs/DATA_MODEL.md` — full schema for all 5 tables: column types, nullability,
>   defaults, FK ON DELETE actions, constraints, and indexes
> - `docs/API_CONTRACT.md` — every endpoint: method, path, request body, success response,
>   error responses with exact status codes
> - `docs/decisions/ADR-001` through `ADR-003` — tech stack, notifier interface pattern,
>   in-process scheduler
>
> After producing these, identify any decisions not yet captured in standalone ADR form
> and write those too. Every claim in the architecture docs must trace back to a
> DECISION_LOG row.

**Outcome:** All four doc types produced. Two additional ADRs written (ADR-004: session
tokens vs JWTs; ADR-005: NewsAPI as data source). Free-tier call budget problem surfaced
in ADR-005: 288 calls/day at 5-min polling vs. 100-call basic limit — developer plan
required. `ASSUMPTION_REGISTER.md` fully resolved; all 13 entries moved to DECIDED or
DEFERRED.
**Output:** `ARCHITECTURE.md`, `DATA_MODEL.md`, `API_CONTRACT.md`; `ADR-001` through
`ADR-005`.

---

## Entry 005 — Project Scaffold
**Date:** 2026-04-20
**Phase:** Implementation — Scaffolding
**Prompt (reconstructed):**
> Architecture is fully documented. Generate the complete project scaffold — every
> directory, every file, every stub — exactly as implied by `ARCHITECTURE.md`. Produce:
> - `Dockerfile` and `docker-compose.yml` (app + postgres, health check, env passthrough)
> - `requirements.txt` (only dependencies justified by ADR-001 — no extras)
> - `.env.example` (all env vars from ARCHITECTURE.md, no values)
> - `.gitignore`
> - Full `app/` tree: `main.py`, `config.py`, `database.py`, `dependencies.py`,
>   `scheduler.py`, `models/` (5 files), `routers/` (4 stubs), `services/` (3 stubs)
> - `alembic/` with `env.py` configured for async SQLAlchemy
>
> Constraints: APScheduler must start in the lifespan hook, not a separate process. The
> `NOTIFIERS` dict pattern must match ADR-002. No test framework.
>
> Before reporting done, verify: every env var in ARCHITECTURE.md appears in config.py;
> no dependency not in ADR-001; module structure matches ARCHITECTURE.md exactly.

**Outcome:** Scaffold accepted after two corrections caught during cross-check:

1. **N+1 query bug in `alert_matcher.py`** — first draft loaded each `User` record
   individually inside the per-alert loop (`db.get(User, alert.user_id)`). With 1,000
   alerts across 100 users this would fire up to 1,000 DB round-trips per cycle.
   Fixed by batch-loading all referenced users into a dict before the loop.

2. **Timezone-awareness fragility in cooldown check** — first draft used
   `.replace(tzinfo=timezone.utc)` unconditionally on `alert.last_notified_at`.
   Incorrect if SQLAlchemy returns a tz-aware datetime (double-applies UTC). Fixed to
   check `last.tzinfo is None` before replacing; `now` and `cooldown_cutoff` moved
   outside the inner loop so they aren't recomputed per iteration.

**Output:** Full project scaffold in `/app/`, `/alembic/`, `Dockerfile`,
`docker-compose.yml`, `requirements.txt`, `.env.example`, `.gitignore`.

---

## Entry 006 — Router Implementation
**Date:** 2026-04-20
**Phase:** Implementation — API Layer
**Prompt (reconstructed):**
> Implement all route handlers. The stubs are in place; fill them in. Source of truth
> for every endpoint is `API_CONTRACT.md` — match it exactly: status codes, request
> body field names, response field names, nothing invented.
>
> Key constraints to enforce:
> - Auth: opaque UUID session tokens (ADR-004). Bearer token from `Authorization` header.
>   Passwords hashed with bcrypt.
> - On login, if `user.email == ADMIN_EMAIL` env var and `is_admin` is false, promote.
> - Alert cap: 10 per user, enforced with a `COUNT()` before INSERT.
> - Slack pre-check: if "slack" is in `channels` at alert creation, user must already
>   have `slack_webhook_url` set. Return 400 if not.
> - `PATCH /api/settings`: only `slack_webhook_url` is mutable. `null` must clear the
>   URL — use Pydantic `model_fields_set` to distinguish "not provided" from "null".
> - Admin view: Jinja2 HTML, 302 to login if unauthenticated, 403 if not admin. Last
>   100 notification log rows, joined to user email and alert name.
>
> After producing the code, check every status code against `API_CONTRACT.md` before
> reporting done.

**Outcome:** Three issues caught during cross-check:

1. **`PATCH /api/settings` null-clear bug** — gating on
   `if body.slack_webhook_url is not None` made it impossible to clear the webhook URL
   by sending `null`. Fixed using `model_fields_set` to distinguish "not provided" from
   "explicitly set to null".

2. **Admin router: inline imports** — `Session` name collision led to model imports
   inside the handler body. Refactored to module-level import as `DBSession`; auth
   logic extracted to `_get_admin_user()` helper.

3. **`Depends(get_db)` and early redirect** — mixing `Depends(get_db)` with early
   `RedirectResponse` returns made session lifecycle ambiguous. Replaced with explicit
   `async with AsyncSessionLocal() as db:` inside the handler, matching the pattern used
   in the scheduler.

**Output:** All route handlers in `app/routers/` (auth, alerts, settings, admin).
`app/dependencies.py` with `get_current_user` and `require_admin`.

---

## Entry 007 — Alembic Migration + Notification Retry
**Date:** 2026-04-20
**Phase:** Implementation — Schema + Retry Logic
**Prompt (reconstructed):**
> Two tasks.
>
> Task 1: Write the initial Alembic migration by hand — do not use autogenerate.
> Cross-check every column against `DATA_MODEL.md`: name, type, nullability, server
> default, FK target, ON DELETE action (CASCADE vs RESTRICT), unique constraints, and
> indexes. The `notifications_sent(user_id, sent_at DESC)` composite index must use
> `op.execute()` with raw DDL because Alembic's `create_index` does not accept
> descending column expressions.
>
> Task 2: Implement the retry notifier service. A second APScheduler job fires every
> 60 seconds. It loads all `notifications_sent` rows with `status='retry_pending'`,
> retries each via the same `Notifier.send()` interface, and updates the existing row
> to `status='sent'` or `status='failed'`. It must NOT insert a new row. If the user,
> alert, or event has been deleted, mark the row `failed` immediately.
>
> Register the retry job in `scheduler.py` alongside the polling job.

**Outcome:** Two issues caught:

1. **`op.create_index` rejects `sa.text()` column expressions** — the composite
   descending index was written with `sa.text("sent_at DESC")` inside the column list,
   which is not valid Alembic syntax. Replaced with `op.execute()` issuing raw DDL.
   Downgrade updated to explicitly drop the index before dropping the table.

2. **`alembic.ini` sqlalchemy.url placeholder** — default `driver://user:pass@localhost/dbname`
   was left in place. Replaced with a comment explaining the URL comes from `DATABASE_URL`
   env var in `alembic/env.py`.

All column-level checks passed: types, nullability, server defaults, FK ON DELETE actions
(CASCADE vs RESTRICT), unique constraints, and index names all match `DATA_MODEL.md`.
Retry logic confirmed to UPDATE the existing row, not INSERT a new one. Orphaned rows
are caught and marked `failed` immediately.

**Output:** `alembic/versions/0001_initial_schema.py`, `app/services/retry_notifier.py`,
`app/scheduler.py` updated with retry job.

---

## Entry 008 — End-to-End Smoke Test
**Date:** 2026-04-20
**Phase:** Validation
**Prompt (reconstructed):**
> Start the stack with `docker compose up -d`. Run the Alembic migration. Then exercise
> every endpoint in `API_CONTRACT.md` with curl (or equivalent). No mocking — real DB,
> real HTTP. For each check, report the exact HTTP status returned. Do not move on until
> all checks pass.
>
> Checks:
> - `POST /api/auth/register` → 201
> - `POST /api/auth/register` duplicate → 409
> - `POST /api/auth/login` → 200 with token
> - `GET /api/alerts` (no alerts) → 200 empty array
> - `POST /api/alerts` (slack channel, no webhook) → 400
> - `POST /api/alerts` (email only) → 201
> - `DELETE /api/alerts/{id}` → 204
> - `DELETE /api/alerts/{id}` wrong user → 404
> - `GET /api/settings` → 200
> - `PATCH /api/settings` valid URL → 200
> - `PATCH /api/settings` invalid URL → 422
> - `PATCH /api/settings` null → 200, clears
> - `POST /api/auth/logout` → 204
> - `GET /api/alerts` after logout (revoked token) → 401
> - `GET /admin` unauthenticated → 302

**Outcome — 3 runs required:**

**Run 1:** App crashed on startup. Zero checks ran.
- **Root cause:** `EmailStr` in Pydantic requires the `email-validator` package, not
  installed by default. `pydantic[email]` was missing from `requirements.txt`. The app
  failed to import on startup before serving any requests.
- **Fix:** Added `pydantic[email]==2.10.4` to `requirements.txt`. Rebuilt image.

**Run 2:** App started. 14/15 executable checks passed. One failure found.
- **Root cause:** `GET /api/alerts` with no token returned HTTP 403, not 401. FastAPI's
  `HTTPBearer` raises 403 (Forbidden) by default when the `Authorization` header is
  absent — treating a missing scheme as forbidden rather than unauthenticated.
  `API_CONTRACT.md` specifies 401 for all unauthenticated requests.
- **Fix:** Changed to `HTTPBearer(auto_error=False)` in `dependencies.py`; added
  explicit `raise HTTPException(status_code=401)` when `credentials is None`. Rebuilt.

**Run 3:** All checks passed. Admin 302 confirmed.

**Output:** `requirements.txt` updated (`pydantic[email]`). `app/dependencies.py` fixed
(401 on missing auth header).

---

## Entry 009 — User-Facing UI
**Date:** 2026-04-20
**Phase:** Implementation — Frontend
**Prompt (reconstructed):**
> Add server-rendered HTML pages for login, register, and a user dashboard. The existing
> admin view is the reference implementation — match its style and approach. Constraints:
> - No JavaScript framework, no build step, no bundler. Inline `<script>` only.
> - Auth: store the Bearer token in `sessionStorage` on login. All API calls from the
>   dashboard use this token in the `Authorization` header. (Known tradeoff: sessionStorage
>   is readable by any JS on the page; acceptable for prototype scope.)
> - `GET /` redirects to `/login`.
> - Register page auto-logs in on success and redirects to dashboard.
> - Dashboard supports: list alerts, create alert, delete alert, view/save/clear Slack
>   webhook URL.
> - New route file `app/routers/pages.py`; register in `main.py`.

**Outcome:** Three pages added with no issues. All three returned 200 after
`docker compose up -d --build`. `GET /` redirects to `/login` as required. Register
auto-login on success confirmed.

**Output:** `app/templates/login.html`, `app/templates/register.html`,
`app/templates/dashboard.html`, `app/routers/pages.py`.
